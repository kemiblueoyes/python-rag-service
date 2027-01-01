"""Render one review status and persist a lossless, size-bounded snapshot."""

import base64
import re

from scripts.docs_impact_run import Stop
from scripts.docs_issue_markdown import LIMIT, sha, text
from scripts.docs_review_models import Approval

MARKER = "<!-- docs-review:v1 -->"
ARCHIVE = "<!-- docs-review-history:v1 "
BLOCK = 40000


def status(a: Approval) -> str:
    cycle = a.current
    base = f"https://github.com/{a.repository}/issues/{a.issue_number}#issuecomment-"
    lines = [
        "## Documentation review",
        "",
        f"Assessment version `{cycle.version}`",
        "",
        "| Item | Finding | Decision | Reviewer | Date (UTC) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key, title in cycle.items.items():
        label = "Release note" if key == "release-note" else key
        vote = a.decisions[key]
        info = "Pending | — | —"
        if vote:
            info = (
                f"[{vote.decision.capitalize()}]({base}{vote.comment_id}) | "
                f"{text(vote.reviewer)} | {vote.decided_at[:10]}"
            )
        lines.append(f"| {label} | {title} | {info} |")
    if a.suspended:
        lines.extend(["", "**Review suspended. No items may proceed.**"])
    else:
        item = next(iter(cycle.items))
        lines.extend(
            [
                "",
                "Submit or revise decisions in a **new comment**. "
                "Include only the items you want to change. Use `approve`, `reject` or "
                "`defer`. Add a reason after ` — ` for rejection or deferral.",
                "",
                "```text",
                f"/docs-review {cycle.version}",
                f"{item} defer — Waiting for confirmation",
                "```",
                "",
                "Editing or deleting a command invalidates its active decisions.",
            ]
        )
    if a.feedback:
        lines.extend(["", "### Commands requiring correction"])
        for cid, message in list(a.feedback.items())[-5:]:
            lines.append(f"- [Comment {cid}]({base}{cid}) — {text(message)}")
    if a.history:
        lines.extend(
            ["", "<details><summary>Recent decisions and revisions</summary>", ""]
        )
        for v in a.history[-8:]:
            reason = " — " + text(v.reason) if v.reason else ""
            state = f" (invalidated, {v.invalidated})" if v.invalidated else ""
            lines.append(
                f"- [r{v.revision} · {v.item}]({base}{v.comment_id}) "
                f"{v.decision}{state} by {text(v.reviewer)} on {v.decided_at[:10]}"
                f"{reason}"
            )
        lines.extend(
            [
                "",
                f"Showing the last {min(8, len(a.history))} of {len(a.history)} "
                "decisions. The record retains all reasons and feedback.",
                "",
                "</details>",
            ]
        )
    return "\n".join(lines)


def snapshot(a: Approval) -> tuple[str, dict[str, str]]:
    visible = status(a)
    data = base64.b64encode(a.model_dump_json().encode()).decode()
    # Store complete blocks by digest. Persistent blocks are reused on retries.
    blocks = {}
    keys: list[str] = []
    while len(visible.encode()) + len(data) + len(keys) * 65 + 256 > LIMIT and data:
        block, data = data[:BLOCK], data[BLOCK:]
        key = sha(block.encode())
        keys.append(key)
        blocks[key] = f"{ARCHIVE}{key} -->\nArchived review history.\n<!-- {block} -->"
    record = f"{','.join(keys)}:{data}"
    digest = sha((visible + "\n" + record).encode())
    body = f"{MARKER}\n{visible}\n\n<!-- record {digest} {record} -->"
    if len(body.encode()) > LIMIT:
        raise Stop("Review table exceeds GitHub's limit. No records were discarded.")
    return body, blocks


def restore(body: str, archives: dict[str, str]) -> Approval:
    match = re.search(
        r"\n\n<!-- record ([a-f0-9]{64}) ([a-f0-9,]*):([A-Za-z0-9+/=]*) -->\Z", body
    )
    if not match:
        raise Stop("Invalid review status. Inspect the managed comment.")
    data = ""
    for key in filter(None, match[2].split(",")):
        part = archives.get(key, "").split("\n")[-1][5:-4]
        if sha(part.encode()) != key:
            raise Stop("Missing or damaged review history. Execution blocked.")
        data += part
    a = Approval.model_validate_json(base64.b64decode(data + match[3], validate=True))
    if snapshot(a)[0] != body:
        raise Stop("Review status integrity check failed.")
    return a
