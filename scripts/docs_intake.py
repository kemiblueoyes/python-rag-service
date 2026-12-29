"""Collect one merged PR's evidence without running code from its checkout."""

import base64
import json
import os
import re
import subprocess
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from urllib.request import Request, urlopen

Record = dict[str, Any]
GENERATED_LABEL = "docs-workflow-generated"
STATUSES = {
    "A": "added",
    "M": "modified",
    "D": "removed",
    "R": "renamed",
    "T": "changed",
}


def require(condition: object, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def github(endpoint: str, token: str) -> Any:
    url = f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}"
    request = Request(
        f"{url}/pulls/{endpoint}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def pr_files(number: int, count: int, token: str) -> list[Record]:
    require(type(count) is int and count > 0, "Missing or empty changed-file count")
    require(count <= 3000, "GitHub truncates PR file lists above 3,000 files")
    files: list[Record] = []
    for offset in range(0, count, 100):
        page = github(f"{number}/files?per_page=100&page={offset // 100 + 1}", token)
        require(
            isinstance(page, list) and len(page) == min(100, count - offset),
            f"Incomplete GitHub file list at offset {offset} (expected {count} total)",
        )
        for item in page:
            # REST patches may be absent or truncated. Always build the diff from Git.
            entry = {
                k: item[k] for k in ("filename", "status", "additions", "deletions")
            }
            if entry["status"] == "renamed":
                entry["previous_filename"] = item["previous_filename"]
            files.append(entry)
    require(len({f["filename"] for f in files}) == count, "Duplicate GitHub file paths")
    return files


def git(root: Path, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=root, input=data, capture_output=True, check=True
    ).stdout


def checkout(root: Path, sha: str) -> None:
    # Share objects with the full Actions checkout. Never switch the caller's branch.
    git(root, "clone", "--shared", "--no-checkout", str(Path.cwd()), ".")
    git(root, "checkout", "--detach", sha)
    require(
        git(root, "rev-parse", "HEAD").decode().strip() == sha, "Wrong checkout SHA"
    )
    require(
        not git(root, "status", "--porcelain", "--untracked-files=all"),
        "Merged checkout is dirty",
    )


def matches(root: Path, diff: list[str], files: list[Record]) -> bool:
    """Cross-check both sides of renames, statuses and line counts."""
    fields = iter(git(root, *diff, "--name-status", "-z").decode().split("\0"))
    names = {}
    for status in fields:
        if not status:
            break
        previous = next(fields) if status.startswith("R") else None
        name = next(fields)
        names[name] = (STATUSES[status[0]], previous)
    if names != {
        f["filename"]: (f["status"], f.get("previous_filename")) for f in files
    }:
        return False

    stats = iter(git(root, *diff, "--numstat", "-z").decode().split("\0"))
    counts = {}
    for line in stats:
        if not line:
            break
        added, removed, name = line.split("\t", 2)
        if not name:  # Rename records have two separate NUL-delimited paths.
            next(stats)
            name = next(stats)
        counts[name] = (0, 0) if added == removed == "-" else (int(added), int(removed))
    return counts == {f["filename"]: (f["additions"], f["deletions"]) for f in files}


def comparison(root: Path, pr: Record, files: list[Record]) -> list[str]:
    sha = pr["merge_commit_sha"]
    parents = git(root, "show", "-s", "--format=%P", sha).decode().split()
    require(len(parents) in (1, 2), "Unsupported or missing merge parents")
    bases = [parents[0]]
    if len(parents) == 2:
        require(parents[1] == pr["head"]["sha"], "Merge parent differs from PR head")
    elif pr["commits"] > 1:
        # A squash has one new commit. A rebase has one per original PR commit.
        # Never assume the final commit alone represents a multi-commit PR.
        history = (
            git(
                root,
                "rev-list",
                "--first-parent",
                f"--max-count={pr['commits']}",
                "--parents",
                sha,
            )
            .decode()
            .splitlines()
        )
        if len(history) == pr["commits"] and all(len(h.split()) == 2 for h in history):
            bases.append(history[-1].split()[1])

    candidates = [
        [
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--find-renames",
            "-l0",
            f"{base}..{sha}",
        ]
        for base in bases
    ]
    verified = [cmd for cmd in candidates if matches(root, cmd, files)]
    require(
        verified, "Git and GitHub disagree on changed files, statuses or line counts"
    )
    require(len(verified) == 1, "Ambiguous squash or rebase comparison range")
    return verified[0]


def verified_patch(root: Path, diff: list[str]) -> Record:
    patch = git(root, *diff, "--no-color", "--full-index", "--binary")
    require(patch, "Missing Git diff")
    # Replay in the disposable clone's index. A missing hunk, file, mode or binary
    # change must prevent the artifact from being marked complete.
    base, sha = diff[-1].split("..")
    git(root, "read-tree", base)
    git(root, "apply", "--cached", "--whitespace=nowarn", "-", data=patch)
    require(
        git(root, "write-tree") == git(root, "rev-parse", f"{sha}^{{tree}}"),
        "Incomplete diff does not reproduce merged tree",
    )
    try:
        return {"encoding": "utf-8", "patch": patch.decode()}
    except UnicodeDecodeError:
        return {"encoding": "base64", "patch": base64.b64encode(patch).decode("ascii")}


def maintenance(root: Path, pr: Record, files: list[Record], span: str) -> bool:
    """Exclude only recognized bot updates with a verified, narrow scope."""
    actor = pr["user"]["login"]
    if actor in {"dependabot[bot]", "renovate[bot]"}:
        return all(
            f["status"] == "modified"
            and f["filename"] in {"uv.lock", "package-lock.json"}
            for f in files
        )
    if (
        actor != "fern-bot[bot]"
        or pr["head"]["ref"] != "fern-autorelease/update"
        or len(files) != 1
        or files[0]["status"] != "modified"
        or files[0]["filename"] != "fern/fern.config.json"
    ):
        return False
    before, after = [
        json.loads(git(root, "show", f"{rev}:fern/fern.config.json"))
        for rev in span.split("..")
    ]
    require(isinstance(before, dict) and isinstance(after, dict), "Invalid Fern config")
    return bool(before.pop("version") != after.pop("version") and before == after)


def merged_metadata(pr: Record, number: int) -> Record:
    sha = pr["merge_commit_sha"]
    metadata = {
        "title": pr["title"],
        "url": pr["html_url"],
        "source": pr["head"]["ref"],
        "target": pr["base"]["ref"],
        "head_sha": pr["head"]["sha"],
        "merged_at": pr["merged_at"],
        "merge_sha": sha,
        "author": pr["user"]["login"],
    }
    for field, value in metadata.items():
        require(isinstance(value, str) and value.strip(), f"Missing PR {field}")
    require("body" in pr, "Missing PR description field")
    require(pr["body"] is None or isinstance(pr["body"], str), "Invalid PR description")
    require(datetime.fromisoformat(pr["merged_at"]).tzinfo, "Missing merge timezone")
    for revision in (sha, metadata["head_sha"]):
        require(re.fullmatch("[0-9a-f]{40}", revision), "Invalid PR revision")
    require(type(pr["commits"]) is int and pr["commits"] > 0, "Invalid PR commit count")
    require(
        pr["html_url"] == f"{os.environ['GITHUB_SERVER_URL']}/"
        f"{os.environ['GITHUB_REPOSITORY']}/pull/{number}",
        "Unexpected PR URL",
    )
    return {
        **metadata,
        "description": pr["body"],
        "commits": pr["commits"],
        "changed_files": pr["changed_files"],
    }


def collect(report: Record, event: Record, token: str) -> None:
    manual = report["event"] == "workflow_dispatch"
    if manual:
        inputs = event["inputs"]
        dry_run = str(inputs.get("dry_run", "true")).lower()
        require(dry_run in ("true", "false"), "Invalid dry_run input")
        requested_dry_run = dry_run == "true"
        report["requested_dry_run"] = requested_dry_run
        number = inputs["pr_number"]
    else:
        require(report["event"] == "pull_request", "Unexpected event")
        number = event["number"]
        requested_dry_run = False
    require(re.fullmatch(r"[1-9][0-9]*", str(number)), "Invalid PR number")
    number = int(number)
    report["number"] = number
    pr = github(str(number), token)
    require(pr["number"] == number, "Unexpected PR number")
    if pr["merged"] is False:
        report.update(status="excluded", reason="PR has not merged")
        return
    require(pr["merged"] is True, "Missing merge state")
    require(isinstance(pr["labels"], list), "Missing PR labels")
    if any(label["name"] == GENERATED_LABEL for label in pr["labels"]):
        report.update(status="excluded", reason=f"Generated PR ({GENERATED_LABEL})")
        return

    metadata = merged_metadata(pr, number)
    report["pr"] = metadata
    sha = metadata["merge_sha"]
    if not manual:
        require(
            metadata["target"] == "dev"
            and event["pull_request"]["merge_commit_sha"] == sha,
            "Merge event and PR disagree on target or revision",
        )
    files = pr_files(number, pr["changed_files"], token)
    report["files"] = files
    with TemporaryDirectory() as folder:
        root = Path(folder)
        checkout(root, sha)
        report["checkout"] = {"sha": sha, "clean": True}
        diff = comparison(root, pr, files)
        report["comparison"] = diff[-1]
        if maintenance(root, pr, files, diff[-1]):
            report.update(status="excluded", reason="Verified automated maintenance")
            return
        report["diff"] = verified_patch(root, diff)
    # Only verified evidence from a PR merged into dev can leave dry-run mode.
    # The ref selected for workflow_dispatch controls the collector, not this policy.
    report["dry_run"] = metadata["target"] != "dev" or requested_dry_run
    report["status"] = "complete"


def summary(report: Record, notes: str = "") -> str:
    number = report.get("number", "unknown")
    lines = [
        f"## Documentation intake for PR #{number} — {report['status']}",
        f"Event `{report['event']}` · Dry run `{report['dry_run']}`",
    ]
    if notes.strip():
        # A longer fence keeps even embedded Markdown fences literal.
        longest = max(map(len, re.findall(r"`+", notes)), default=0)
        fence = "`" * max(3, longest + 1)
        lines.extend(["### Test notes", f"{fence}\n{notes}\n{fence}"])
    if pr := report.get("pr"):
        title = " ".join(pr["title"].splitlines())
        lines += [
            f"[PR #{number}]({pr['url']}) merged {pr['merged_at']}",
            f"    {title}\n    {pr['source']} → {pr['target']}\n    {pr['merge_sha']}",
            f"GitHub reported {pr['changed_files']} changed files.",
        ]
        if report["event"] == "workflow_dispatch" and pr["target"] != "dev":
            lines.append(
                "Manual replays of PRs merged outside `dev` always run in dry-run mode."
            )
        if not pr["description"]:
            lines.append("The PR has no description.")
    if span := report.get("comparison"):
        lines.append(f"Verified file list using `git diff {span}`.")
    if report["status"] == "complete":
        lines.append(
            "The Git patch reproduced the merged tree. "
            "See docs-intake.json for the complete file list and diff."
        )
    else:
        lines.append(
            f"Processing stopped.\n\n    {' '.join(report['reason'].splitlines())}"
        )
    return "\n\n".join(lines) + "\n"


def main() -> int:
    report: Record = {
        "schema_version": 1,
        "event": os.environ["GITHUB_EVENT_NAME"],
        "repository": os.environ["GITHUB_REPOSITORY"],
        "workflow_sha": os.environ["GITHUB_SHA"],
        "dry_run": True,
        "status": "incomplete",
    }
    notes = ""
    try:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        if report["event"] == "workflow_dispatch" and isinstance(event["inputs"], dict):
            value = event["inputs"].get("test_notes")
            if isinstance(value, str):
                notes = value
        collect(report, event, os.environ.pop("GH_TOKEN"))
    except subprocess.CalledProcessError as exc:
        report["reason"] = {
            "checkout": "Could not check out the merged SHA from Git history.",
            "apply": "Invalid or truncated diff. Git could not replay the patch.",
        }.get(exc.cmd[1], f"git {exc.cmd[1]} failed (exit {exc.returncode}).")
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        HTTPException,
        StopIteration,
    ) as exc:
        report["reason"] = f"Missing or invalid evidence ({type(exc).__name__}) {exc}"

    artifact = Path(os.environ["RUNNER_TEMP"]) / "docs-intake.json"
    artifact.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
        stream.write(summary(report, notes))
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        print(f"ready={str(report['status'] == 'complete').lower()}", file=stream)
        print(f"dry_run={str(report['dry_run']).lower()}", file=stream)
    return int(report["status"] == "incomplete")


if __name__ == "__main__":
    raise SystemExit(main())
