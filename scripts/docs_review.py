"""Authenticate human commands and reconcile one documentation assessment Issue."""

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any, Literal

from jsonschema import Draft202012Validator

from scripts.docs_impact import SCHEMAS, read_json
from scripts.docs_impact_models import AssessmentReference
from scripts.docs_impact_run import Stop
from scripts.docs_issue import load_assessment, positive
from scripts.docs_issue_github import GitHub, owned, verify
from scripts.docs_issue_markdown import sha, text
from scripts.docs_review_markdown import ARCHIVE, MARKER, restore, snapshot
from scripts.docs_review_models import Approval, Cycle, Vote

SCHEMA = SCHEMAS / "docs-review.v1.schema.json"
Row = dict[str, Any]


class ReviewGitHub(GitHub):
    def allow_comment_edit(self, route: str) -> bool:
        return bool(re.fullmatch(r"issues/comments/[1-9]\d*", route))

    def request(
        self, route: str, method: str = "GET", data: Row | None = None
    ) -> bytes:
        if method != "GET" and not (
            (method == "POST" and re.fullmatch(r"issues/[1-9]\d*/comments", route))
            or (method == "PATCH" and self.allow_comment_edit(route))
        ):
            raise Stop("Review may write only Issue comments.")
        return super().request(route, method, data)


def reviewers(env: dict[str, str]) -> set[int]:
    ids = {positive(env["REVIEW_OWNER_ID"])}
    extra = env.get("DOCS_REVIEWER_IDS", "").strip()
    if extra:
        ids.update(positive(x.strip()) for x in extra.split(","))
    return ids


def authorized(comment: Row, allowed: set[int]) -> bool:
    user = comment.get("user") or {}
    return (
        user.get("type") == "User"
        and user.get("id") in allowed
        and not comment.get("performed_via_github_app")
        and not user.get("login", "").endswith("[bot]")
    )


def command(body: str, c: Cycle) -> dict[str, tuple[str, str | None]]:
    lines = body.strip().splitlines()
    if lines[0].strip() != f"/docs-review {c.version}":
        raise Stop(f"Missing or outdated version. Start with /docs-review {c.version}.")
    if len(lines) == 1:
        raise Stop("Add at least one item and decision below the command.")
    result = {}
    for n, line in enumerate(lines[1:], 2):
        match = re.fullmatch(
            r"(F[0-9]+|release-note) +(approve|reject|defer)(?: +— +(.+))?",
            line.strip(),
        )
        if not match:
            raise Stop(
                f"Line {n} needs an ID and approve, reject or defer."
                " Use an em dash before a reason."
            )
        key, action, reason = match.groups()
        if key not in c.items:
            raise Stop(
                f"Unknown item on line {n}. Use an ID from the table or release-note."
            )
        if key in result:
            raise Stop(f"Duplicate item on line {n}. Keep one decision per item.")
        if reason and (action == "approve" or len(reason) > 500):
            raise Stop("Use reasons of up to 500 characters only for reject or defer.")
        if (
            key == "release-note"
            and action == "approve"
            and c.recommendation != "needed"
        ):
            raise Stop(
                "Only a needed release note can be approved. Request reassessment."
            )
        result[key] = (
            {"approve": "approved", "reject": "rejected", "defer": "deferred"}[action],
            reason,
        )
    return result


def reconcile(
    a: Approval, comments: list[Row], allowed: set[int], edited: int = 0
) -> Approval:
    """Process every missed comment, never interpreting an edit as a new vote."""
    a = a.model_copy(deep=True)
    index = {x["id"]: x for x in comments}
    if len(index) != len(comments):
        raise Stop("Inconsistent comment listing. Reconcile again.")
    for v in a.history:
        if v.invalidated or v.revision != a.current.revision:
            continue
        row = index.get(v.comment_id)
        if row is None:
            v.invalidated = "deleted"
        elif not authorized(row, allowed) or row["user"]["id"] != v.reviewer_id:
            v.invalidated = "unauthorized"
        elif (
            row["updated_at"] != row["created_at"]
            or row["id"] == edited
            or sha(row["body"].encode()) != v.comment_sha256
        ):
            v.invalidated = "edited"
        elif (
            command(row["body"], a.current).get(v.item) != (v.decision, v.reason)
            or row["created_at"] != v.decided_at
        ):
            raise Stop("Stored decision does not match its original human command.")
    latest = a.latest()
    for cid, row in sorted(index.items()):
        body = row.get("body") or ""
        if not body.lstrip().lower().startswith("/docs-review"):
            continue
        if not authorized(row, allowed):
            # Granting access later must not accept a previously rejected command.
            if (row.get("user") or {}).get("type") == "User":
                a.through = max(a.through, cid)
            continue
        if cid <= a.through and cid != edited:
            continue
        if cid == edited or row["updated_at"] != row["created_at"]:
            a.feedback[str(cid)] = (
                "Edited commands cannot be used. Submit a new comment."
            )
            a.through = max(a.through, cid)
            continue
        a.through = cid
        try:
            entries = command(body, a.current)
        except Stop as exc:
            a.feedback[str(cid)] = str(exc)
            continue
        for key, (action, reason) in entries.items():
            old = latest[key]
            if old and (old.decision, old.reason, old.reviewer_id) == (
                action,
                reason,
                row["user"]["id"],
            ):
                continue
            a.history.append(
                Vote.model_validate(
                    dict(
                        item=key,
                        decision=action,
                        reason=reason,
                        revision=a.current.revision,
                        comment_id=cid,
                        comment_sha256=sha(body.encode()),
                        reviewer_id=row["user"]["id"],
                        reviewer=row["user"]["login"],
                        decided_at=row["created_at"],
                    )
                )
            )
            latest[key] = a.history[-1]
    a.decisions = a.latest()
    return Approval.model_validate(a.model_dump())


def assessment(issue: Row, repo: str, pr: int, revision: int, nonce: str) -> Cycle:
    marker = f"<!-- docs-assessment:v1 {repo} PR {pr} -->"
    fingerprint = verify(issue, marker)
    body = issue["body"].replace("\r\n", "\n")
    digest = re.search(r"Assessment revision \(SHA-256\) `([a-f0-9]{64})`\Z", body)
    note = re.search(
        r"^\*\*Recommendation — (needed|not needed|uncertain)\*\*$", body, re.M
    )
    count = re.search(r" · (\d+) findings? · ", body)
    rows = re.findall(r"^### (F\d+) — (.+)$", body, re.M)
    items = dict(rows)
    if (
        not digest
        or not note
        or not count
        or len(rows) != int(count[1])
        or len(items) != len(rows)
    ):
        raise Stop("Cannot verify assessment items. Check the original Issue.")
    # Titles are already escaped by the trusted Issue renderer.
    justification = body[note.end() :].strip().splitlines()[0]
    title = re.split(r"(?<=[.!?]) +", justification)[0]
    items["release-note"] = f"{title} ({note[1]})"
    return Cycle.model_validate(
        dict(
            assessment_reference=dict(schema_version=1, sha256=digest[1]),
            revision=revision,
            fingerprint=fingerprint,
            items=items,
            recommendation=note[1],
            cycle_id=sha(f"{repo}/{issue['number']}/{revision}/{nonce}".encode()),
        )
    )


def comments_state(comments: list[Row]) -> tuple[Row | None, Approval | None]:
    managed = None
    blocks = {}
    for row in comments:
        if not owned(row):
            continue
        body = (row.get("body") or "").replace("\r\n", "\n")
        if body.startswith(ARCHIVE):
            blocks[body[len(ARCHIVE) :].split(" ")[0]] = body
        if body.startswith(MARKER) or "## Documentation review\n" in body:
            if managed:
                raise Stop("Multiple review status comments. Inspect manually.")
            managed = row
    if not managed:
        return None, None
    return managed, restore(managed["body"].replace("\r\n", "\n"), blocks)


def save(
    api: GitHub, issue: Row, comments: list[Row], managed: Row | None, a: Approval
) -> None:
    body, blocks = snapshot(a)
    if api.dry or (managed and managed["body"] == body):
        return
    route = f"issues/{a.issue_number}"

    def write(path: str, method: str, content: str) -> None:
        saved = json.loads(api.request(path, method, {"body": content}))
        if not owned(saved) or saved["body"] != content:
            raise Stop("Review write unconfirmed. Reconcile before proceeding.")

    current_issue = api.get(route)
    if (
        current_issue["body"] != issue["body"]
        or current_issue["state"] != "open"
        or not owned(current_issue)
    ):
        raise Stop("Assessment changed during review. Reconcile again.")
    existing = {x["body"] for x in comments if owned(x)}
    for part in blocks.values():
        if part not in existing:
            write(route + "/comments", "POST", part)
    if managed:
        path = f"issues/comments/{positive(str(managed['id']))}"
        current = api.get(path)
        if not owned(current) or current["body"] != managed["body"]:
            raise Stop("Concurrent review update. Reconcile again.")
        write(path, "PATCH", body)
    else:
        write(route + "/comments", "POST", body)


def sync(
    api: GitHub,
    number: int,
    pr: int,
    env: dict[str, str],
    mode: Literal["initialize", "review", "suspend", "check", "intake"] = "review",
) -> Approval:
    if not api.dry and env.get("DOCS_REVIEW_ENABLED") != "true":
        raise Stop("Review processing disabled.")
    route = f"issues/{number}"
    issue = api.get(route)
    if issue["number"] != number or issue["state"] != "open":
        raise Stop("Only open assessment Issues can be reviewed.")
    comments = list(api.pages(route + "/comments"))
    managed, a = comments_state(comments)
    nonce = env["GITHUB_RUN_ID"] + "-" + env["GITHUB_RUN_ATTEMPT"]
    c = assessment(issue, api.repository, pr, 1, nonce)
    if a and (a.repository, a.issue_number, a.pr_number) != (
        api.repository,
        number,
        pr,
    ):
        raise Stop("Review belongs to a different assessment Issue.")
    high = max((x["id"] for x in comments), default=0)
    if not a:
        if mode not in ("initialize", "intake", "suspend"):
            raise Stop("Missing review record. Initialize a fresh review manually.")
        if any("/docs-review" in (x.get("body") or "") for x in comments):
            c.revision = positive(env["GITHUB_RUN_ID"])
        a = Approval(
            repository=api.repository,
            issue_number=number,
            pr_number=pr,
            cycles=[c],
            through=high,
            suspended=mode == "suspend",
            decisions=dict.fromkeys(c.items),
        )
    elif mode == "suspend":
        a.suspended = True
        a.decisions = a.latest()
    elif (
        a.suspended
        or c.assessment_reference != a.current.assessment_reference
        or c.fingerprint != a.current.fingerprint
    ):
        if mode != "intake":
            raise Stop("Assessment changed or suspended. Reconcile via intake.")
        c = assessment(issue, api.repository, pr, a.current.revision + 1, nonce)
        a.cycles.append(c)
        a.through = max(high, a.through)
        a.suspended = False
        a.decisions = a.latest()
    elif c.items != a.current.items or c.recommendation != a.current.recommendation:
        raise Stop("Assessment items changed unexpectedly.")
    if mode != "suspend":
        updated = reconcile(a, comments, reviewers(env), int(env.get("EDITED_ID") or 0))
        if mode == "check" and updated != a:
            raise Stop("Review needs reconciliation.")
        a = updated
    validate_record(a)
    if mode != "check":
        save(api, issue, comments, managed, a)
    return a


def validate_record(a: Approval) -> None:
    schema = read_json(SCHEMA)
    if schema != Approval.model_json_schema() or not Draft202012Validator(
        schema
    ).is_valid(a.model_dump(mode="json")):
        raise Stop("Invalid review record or schema drift.")


def authorize(
    api: GitHub,
    env: dict[str, str],
    number: int,
    pr: int,
    record: Path,
    assessment_path: Path,
    item: str,
) -> Vote:
    """Future consumers must call this immediately before each individual action."""
    if (
        env.get("DOCS_REVIEW_ENABLED") != "true"
        or api.repository != env["GITHUB_REPOSITORY"]
    ):
        raise Stop("Review unavailable.")
    supplied = Approval.model_validate(read_json(record))
    validate_record(supplied)
    live = sync(api, number, pr, env, "check")
    assessment_file = load_assessment(assessment_path)
    reference = AssessmentReference(
        schema_version=assessment_file.schema_version,
        sha256=sha(assessment_path.read_bytes()),
    )
    vote = live.decisions.get(item)
    if (
        live != supplied
        or live.current.assessment_reference != reference
        or assessment_file.scope.pr_url
        != f"https://github.com/{api.repository}/pull/{pr}"
        or set(live.decisions)
        != {f.id for f in assessment_file.findings} | {"release-note"}
        or live.current.recommendation != assessment_file.release_note.recommendation
        or not vote
        or vote.decision != "approved"
    ):
        raise Stop("Item has no verified current approval.")
    return vote


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["schema", "workflow"])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.command == "schema":
        data = json.dumps(Approval.model_json_schema(), indent=2) + "\n"
        if args.check:
            if SCHEMA.read_text() != data:
                raise Stop("Review schema drift.")
        else:
            SCHEMA.write_text(data)
        return 0
    env = dict(os.environ)
    manual = env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
    dry = env.get("PREVIEW") != "false" or env.get("DOCS_REVIEW_ENABLED") != "true"
    api = ReviewGitHub(env["GITHUB_REPOSITORY"], dry=dry)
    folder = Path(env["RUNNER_TEMP"]) / "review"
    folder.mkdir(exist_ok=True)
    with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        try:
            a = sync(
                api,
                positive(env["ISSUE_NUMBER"]),
                positive(env["PR_NUMBER"]),
                env,
                "initialize"
                if manual and env.get("INITIALIZE") == "true"
                else "review",
            )
            body = snapshot(a)[0]
            (folder / "status.md").write_text(body)
            (folder / ("preview.json" if dry else "approval.json")).write_text(
                a.model_dump_json(indent=2) + "\n"
            )
            print("Preview only" if dry else "Review reconciled", file=summary)
            print(body.split("\n\n<!-- record ")[0], file=summary)
            return 0
        except Stop as exc:
            print("Review blocked. " + text(str(exc)), file=summary)
        except Exception as exc:
            print(
                f"Review blocked ({type(exc).__name__}). Check access and records.",
                file=summary,
            )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
