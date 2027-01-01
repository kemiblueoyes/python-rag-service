"""Manage only the workflow-owned assessment for one verified pull request."""

import json
import re
import subprocess
from collections.abc import Callable, Iterator
from typing import Any

from scripts.docs_impact_run import Stop
from scripts.docs_issue_markdown import LIMIT, Proposal, sha

Record = dict[str, Any]


class GitHub:
    """Use the runner's gh client with fixed repository-relative REST routes."""

    def __init__(self, repository: str, *, dry: bool):
        self.repository = repository
        self.dry = dry

    def allow_comment_edit(self, route: str) -> bool:
        return False

    def request(
        self, route: str, method: str = "GET", data: Record | None = None
    ) -> bytes:
        allowed_write = (
            (method, route) == ("POST", "issues")
            or (method == "POST" and re.fullmatch(r"issues/\d+/comments", route))
            or (
                method == "PATCH"
                and (
                    re.fullmatch(r"issues/\d+", route) or self.allow_comment_edit(route)
                )
            )
        )
        if method != "GET" and (self.dry or not allowed_write):
            raise Stop("Blocked an unexpected GitHub write.")
        args = [
            "gh",
            "api",
            "--hostname",
            "github.com",
            "--method",
            method,
            f"repos/{self.repository}/{route}",
        ]
        if data is not None:
            args.extend(["--input", "-"])
        response = subprocess.run(
            args,
            input=json.dumps(data).encode() if data else None,
            capture_output=True,
            timeout=60,
        )
        if response.returncode:
            status = re.search(rb"HTTP (\d{3})", response.stderr)
            code = status[1].decode() if status else "error"
            raise Stop(
                f"GitHub {method} {code}. Check permissions, artifact retention "
                "and Issue history before retrying."
            )
        return response.stdout

    def get(self, route: str) -> Record:
        result = json.loads(self.request(route))
        if not isinstance(result, dict):
            raise Stop("Unexpected GitHub object.")
        return result

    def pages(self, route: str) -> Iterator[Record]:
        sep = "&" if "?" in route else "?"
        for page in range(1, 1001):
            items = json.loads(self.request(f"{route}{sep}per_page=100&page={page}"))
            if not isinstance(items, list):
                raise Stop("Incomplete GitHub listing.")
            yield from items
            if len(items) < 100:
                return
        raise Stop("Listing too large to rule out duplicates.")


def owned(record: Record) -> bool:
    author = record.get("user") or {}
    return bool(
        author.get("login") == "github-actions[bot]"
        and author["type"] == "Bot"
        and author["id"] == 41898282
    )


def verify(issue: Record, proposal: Proposal | str) -> str:
    marker = proposal if isinstance(proposal, str) else proposal.marker
    if not owned(issue) or "pull_request" in issue:
        raise Stop("Conflicting Issue owner. Inspect the marker manually.")
    body = (issue["body"] or "").replace("\r\n", "\n")
    header, _, content = body.partition("\n\n")
    match = re.fullmatch(
        re.escape(marker)
        + r"\n<!-- comparison ([a-f0-9]{64}) content ([a-f0-9]{64}) -->",
        header,
    )
    if not match or sha((match[1] + "\n" + content).encode()) != match[2]:
        raise Stop(
            f"Issue #{issue['number']} has edits or a damaged marker. Review manually."
        )
    return str(match[1])


def manage(
    api: GitHub, p: Proposal, review: Callable[[int, bool], None] | None = None
) -> str:
    prefix = p.title.split(" — ", 1)[0] + " — "
    matches = []
    for issue in api.pages("issues?state=all&sort=created&direction=asc"):
        if "pull_request" in issue:
            continue
        body = issue["body"] or ""
        if (
            p.marker in body
            or issue["title"].startswith(prefix)
            or (
                owned(issue)
                and (
                    "## Documentation impact" in body
                    or body.startswith("<!-- docs-assessment:")
                )
                and f"/pull/{p.number})" in body
            )
        ):
            matches.append(issue)
    if len(matches) > 1:
        raise Stop(
            "Multiple matching Issues. Resolve duplicate markers before retrying."
        )
    if not matches:
        if not p.actionable:
            return "Skip — no documentation work was recommended."
        if not any(label["name"] == "documentation" for label in api.pages("labels")):
            raise Stop(
                "Missing documentation label. Restore it before creating an Issue."
            )
        if api.dry:
            return "Would create a documentation Issue."
        created = json.loads(
            api.request(
                "issues",
                "POST",
                dict(title=p.title, body=p.body, labels=["documentation"]),
            )
        )
        if (
            verify(created, p) != p.fingerprint
            or created["state"] != "open"
            or not any(x["name"] == "documentation" for x in created["labels"])
        ):
            raise Stop("Creation response mismatch. Inspect Issues before retrying.")
        if review:
            review(created["number"], False)
        return f"Created Issue #{created['number']}."

    old = matches[0]
    number = int(old["number"])
    previous = verify(old, p)
    if not p.actionable:
        if review and not api.dry and old["state"] == "open":
            review(number, True)
        return (
            f"Flag Issue #{number} for review — now Not needed. State left unchanged."
        )
    if old["state"] == "closed":
        return f"Flag closed Issue #{number} for human review. No reopening."
    if old["state"] != "open":
        raise Stop("Unknown Issue state.")
    if previous == p.fingerprint:
        if review and not api.dry:
            review(number, False)
        return f"Skip Issue #{number} — equivalent assessment."
    route = f"issues/{number}"
    archive = (
        f"**Previous assessment before reassessment of Issue #{number}**\n\n"
        + old["body"]
    )
    if len(archive) > LIMIT:
        raise Stop(
            "History exceeds the comment limit. Preserve the assessment manually."
        )
    if api.dry:
        return f"Would archive the previous assessment and update Issue #{number}."
    if review:
        review(number, True)
    # Preserve the complete prior snapshot before touching the current body.
    # A retry after an interrupted PATCH can reuse the existing archive.
    comments = route + "/comments"
    if not any(owned(c) and c["body"] == archive for c in api.pages(comments)):
        saved = json.loads(api.request(comments, "POST", {"body": archive}))
        if not owned(saved) or saved["body"] != archive:
            raise Stop("Could not confirm assessment history. Inspect the Issue.")
    current = api.get(route)
    if (
        current["state"] != "open"
        or verify(current, p) != previous
        or current["body"] != old["body"]
        or current["number"] != number
    ):
        raise Stop("Issue changed during reassessment. Inspect its history.")
    updated = json.loads(api.request(route, "PATCH", {"body": p.body}))
    if (
        updated["number"] != number
        or updated["body"] != p.body
        or verify(updated, p) != p.fingerprint
    ):
        raise Stop("Could not confirm Issue update. Inspect its history.")
    if review:
        review(number, False)
    return f"Updated Issue #{number}. Previous assessment retained in a comment."
