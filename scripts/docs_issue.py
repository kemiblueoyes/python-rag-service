"""Preview an assessment locally or manage an Issue from trusted Actions artifacts."""

import argparse
import io
import os
import re
import subprocess
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from scripts import docs_impact as impact
from scripts.docs_impact_models import ImpactAssessment, ImpactConclusions
from scripts.docs_impact_run import Stop, evidence, validate_json
from scripts.docs_intake import git
from scripts.docs_issue_github import GitHub, manage
from scripts.docs_issue_markdown import LIMIT, Proposal, Source, render, sha, text

FILES = {"assessment.json", "conclusions.json", "execution.json"}
MAX_ARCHIVE = 16 * 1024 * 1024


def positive(value: str) -> int:
    if not re.fullmatch("[1-9][0-9]{0,19}", value):
        raise Stop("Expected a positive PR, run or artifact number.")
    return int(value)


def download(
    api: GitHub, env: dict[str, str], folder: Path
) -> tuple[int, int, str, str]:
    """Bind a fresh upload or a previous trusted manual run to its immutable archive."""
    source = env.get("SOURCE_RUN", "")
    if source:
        run_id = positive(source)
        run = api.get(f"actions/runs/{run_id}")
        revision = run["head_sha"]
        attempt = positive(str(run["run_attempt"]))
        if (
            run["id"] != run_id
            or run["path"] != ".github/workflows/docs-intake.yml"
            or run["repository"]["full_name"] != api.repository
            or run["head_repository"]["full_name"] != api.repository
            or run["event"] != "workflow_dispatch"
            or run["conclusion"] != "success"
            or run["status"] != "completed"
            or not re.fullmatch("[a-f0-9]{40}", revision)
            or "refs/heads/" + run["head_branch"] != env["GITHUB_REF"]
            or env["GITHUB_EVENT_NAME"] != "workflow_dispatch"
        ):
            raise Stop(
                "Replay requires a successful trusted manual intake on this branch."
            )
        git(Path.cwd(), "merge-base", "--is-ancestor", revision, env["GITHUB_SHA"])
        name = f"docs-impact-{run_id}-{attempt}"
        result = api.get(f"actions/runs/{run_id}/artifacts?name={name}")
        if result["total_count"] != 1 or len(result["artifacts"]) != 1:
            raise Stop("Missing or ambiguous prior assessment artifact.")
        item = result["artifacts"][0]
        if item["workflow_run"]["head_sha"] != revision:
            raise Stop("Artifact revision mismatch.")
        event = run["event"]
    else:
        run_id = positive(env["GITHUB_RUN_ID"])
        attempt = positive(env["GITHUB_RUN_ATTEMPT"])
        revision = env["GITHUB_SHA"]
        event = env["GITHUB_EVENT_NAME"]
        item = api.get(f"actions/artifacts/{positive(env['IMPACT_ID'])}")
        if str(item["id"]) != env["IMPACT_ID"]:
            raise Stop("Unexpected assessment artifact ID.")
    if (
        item["expired"] is not False
        or item["workflow_run"]["id"] != run_id
        or item["name"] != f"docs-impact-{run_id}-{attempt}"
        or not 0 < item["size_in_bytes"] <= MAX_ARCHIVE
    ):
        raise Stop("Artifact expired, too large or from another run.")
    artifact = positive(str(item["id"]))
    data = api.request(f"actions/artifacts/{artifact}/zip")
    if item["digest"] != "sha256:" + sha(data):
        raise Stop("Artifact checksum mismatch.")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if (
            len(z.namelist()) != len(FILES)
            or set(z.namelist()) != FILES
            or sum(x.file_size for x in z.infolist()) > MAX_ARCHIVE
        ):
            raise Stop("Expected only assessment, execution and conclusions JSON.")
        for name in FILES:
            (folder / name).write_bytes(z.read(name))
    return run_id, attempt, revision, event


def load_assessment(path: Path) -> ImpactAssessment:
    impact.generate(check=True)
    return ImpactAssessment.model_validate(validate_json(path, ""))


def generation_time(report: dict[str, Any]) -> datetime:
    return datetime.fromtimestamp(report["started"] + report["duration_seconds"], UTC)


def preview_only(env: dict[str, str]) -> bool:
    # Keep the intake flag intact for independent evidence verification.
    return env["DRY_RUN"] != "false" or env.get("DOCS_ISSUE_ENABLED") != "true"


def verified(api: GitHub, env: dict[str, str], folder: Path, intake: Path) -> Proposal:
    if (
        env["GITHUB_REF"] not in {"refs/heads/dev", "refs/heads/test/docs-workflow"}
        or git(Path.cwd(), "rev-parse", "HEAD").decode().strip() != env["GITHUB_SHA"]
        or env["GITHUB_EVENT_NAME"] not in {"workflow_dispatch", "pull_request"}
        or env["GITHUB_REPOSITORY"] != api.repository
        or api.dry != preview_only(env)
    ):
        raise Stop("Untrusted execution or live Issue management disabled.")
    item = evidence(intake, env)
    run, attempt, revision, event = download(api, env, folder)
    path = folder / "assessment.json"
    a = load_assessment(path)
    impact.verify_scope(a, item, None)
    conclusions = ImpactConclusions.model_validate(
        validate_json(folder / "conclusions.json", ".agent")
    )
    record = impact.read_json(folder / "execution.json")
    if (
        record["status"] != "validated"
        or record["skill"] != "wf-docs-impact"
        or record["action_result"] != "success"
        or record["error"] is not None
        or record["event"] != event
        or record["workflow_sha"] != revision
        or record["run_id"] != str(run)
        or record["attempt"] != str(attempt)
        or record["pr"] != str(item.number)
        or record["merged_revision"] != item.pr.merge_sha
        or conclusions.model_dump()
        != a.model_dump(include=set(ImpactConclusions.model_fields))
    ):
        raise Stop("Execution provenance or validated conclusions disagree.")
    title = impact.read_json(intake)["pr"]["title"]
    source = Source(api.repository, title, run, attempt, generation_time(record))
    return render(a, source, sha(path.read_bytes()))


def publish(
    api: GitHub, p: Proposal, preview: Path, env: dict[str, str] | None = None
) -> str:
    def review(number: int, suspend: bool) -> None:
        from scripts.docs_review import ReviewGitHub, sync
        from scripts.docs_review_markdown import MARKER

        if not env or api.dry:
            return
        if env.get("DOCS_REVIEW_ENABLED") != "true":
            if suspend and any(
                (x.get("body") or "").startswith(MARKER)
                for x in api.pages(f"issues/{number}/comments")
            ):
                raise Stop(
                    "Enable review to suspend existing approvals before reassessment."
                )
            return
        client = ReviewGitHub(api.repository, dry=False)
        a = sync(client, number, p.number, env, "suspend" if suspend else "intake")
        folder = Path(env["RUNNER_TEMP"]) / "review"
        folder.mkdir(exist_ok=True)
        (folder / "approval.json").write_text(a.model_dump_json(indent=2))

    if not p.actionable and not api.dry:
        return manage(api, p, review)
    preview.write_text(p.body, encoding="utf-8")
    if len(p.body) > LIMIT:
        raise Stop(
            "Issue exceeds 65,536 characters. Review the complete preview artifact."
        )
    return manage(api, p, review)


def hosted(env: dict[str, str]) -> int:
    temp = Path(env["RUNNER_TEMP"])
    with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print("## Documentation Issue\n", file=summary)
        try:
            api = GitHub(env["GITHUB_REPOSITORY"], dry=preview_only(env))
            with TemporaryDirectory() as folder:
                p = verified(api, env, Path(folder), temp / "verified/docs-intake.json")
            print(f"**{text(p.title)}**\n", file=summary)
            if env["DRY_RUN"] == "true":
                print("Dry run\n", file=summary)
            elif api.dry:
                print("Preview only — DOCS_ISSUE_ENABLED is not true.\n", file=summary)
            else:
                print("Live run\n", file=summary)
            action = publish(api, p, temp / "issue-preview.md", env)
            action = re.sub(
                r"Issue #(\d+)",
                lambda m: (
                    f"[Issue #{m[1]}](https://github.com/{api.repository}/issues/{m[1]})"
                ),
                action,
            )
            print(action, file=summary)
            return 0
        except Stop as exc:
            print("**Stopped.** " + text(str(exc)), file=summary)
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
            subprocess.SubprocessError,
            zipfile.BadZipFile,
        ) as exc:
            print(
                f"**Stopped.** {type(exc).__name__}. Check artifacts, schema, "
                "trusted history and GitHub access.",
                file=summary,
            )
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("workflow")
    local = commands.add_parser("preview")
    local.add_argument("assessment", type=Path)
    local.add_argument("--title", required=True)
    local.add_argument("--execution", type=Path)
    local.add_argument("--output", type=Path, default=Path("issue-preview.md"))
    args = parser.parse_args()
    if args.command == "workflow":
        return hosted(dict(os.environ))
    a = load_assessment(args.assessment)
    repo = a.scope.pr_url.removeprefix("https://github.com/").rsplit("/pull/", 1)[0]
    source = Source(repo, args.title, None, 1, None)
    if args.execution:
        r = impact.read_json(args.execution)
        if (
            r["status"] != "validated"
            or r["pr"] != str(a.scope.pr_number)
            or r["merged_revision"] != a.scope.merged_revision
        ):
            raise Stop("Execution does not match the assessment.")
        source = Source(
            repo,
            args.title,
            positive(r["run_id"]),
            positive(r["attempt"]),
            generation_time(r),
        )
    p = render(a, source, sha(args.assessment.read_bytes()))
    args.output.write_text(p.body, encoding="utf-8")
    print(p.title)
    print("Actionable" if p.actionable else "No Issue needed")
    if len(p.body) > LIMIT:
        raise Stop("Oversized Issue. See complete preview.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
