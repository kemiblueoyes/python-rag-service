"""Offline integration tests using Git objects in a disposable repository."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import yaml

from scripts import docs_intake as intake


def commit(root: Path, *parents: str) -> str:
    intake.git(root, "add", "-A")
    tree = intake.git(root, "write-tree").decode().strip()
    args = [arg for parent in parents for arg in ("-p", parent)]
    return (
        intake.git(root, "commit-tree", tree, *args, "-m", "fixture").decode().strip()
    )


def file(
    name: str, status: str, added: int, removed: int, **extra: str
) -> dict[str, Any]:
    return dict(
        filename=name, status=status, additions=added, deletions=removed, **extra
    )


@pytest.fixture
def history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    root = tmp_path / "source"
    root.mkdir()
    monkeypatch.chdir(root)
    intake.git(root, "init", "-q")
    intake.git(root, "config", "user.name", "Test")
    intake.git(root, "config", "user.email", "fixture@example.org")
    (root / "old").write_text("rename\n")
    (root / "deleted").write_text("remove\n")
    (root / "code").write_text("old\n")
    base = commit(root)
    (root / "old").rename(root / "new name")
    (root / "deleted").unlink()
    (root / "code").write_text("new\n")
    first = commit(root, base)
    (root / "binary").write_bytes(b"\x00\x01\xff")
    (root / "added").write_text("complete\nsecond line\n")
    head = commit(root, first)
    merge = commit(root, base, head)
    (root / "later").write_text("unrelated\n")
    later = commit(root, merge)
    intake.git(root, "update-ref", "HEAD", later)
    (root / "local").write_text("untracked\n")
    files = [
        file("added", "added", 2, 0, patch="truncated"),
        file("binary", "added", 0, 0),
        file("code", "modified", 1, 1),
        file("deleted", "removed", 0, 1),
        file("new name", "renamed", 0, 0, previous_filename="old"),
    ]
    pr = {
        "number": 42,
        "merged": True,
        "merged_at": "2026-10-01T12:00:00Z",
        "title": "Example",
        "body": "Description",
        "labels": [],
        "html_url": "https://github.com/owner/repo/pull/42",
        "head": {"ref": "feature", "sha": head},
        "base": {"ref": "dev", "sha": later},
        "merge_commit_sha": merge,
        "commits": 2,
        "changed_files": len(files),
        "user": {"login": "author"},
    }
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("GITHUB_SHA", later)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    for key in ("GITHUB_EVENT_PATH", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
        monkeypatch.setenv(key, str(tmp_path / key))
    return dict(
        pr=pr, files=files, base=base, first=first, head=head, merge=merge, later=later
    )


def run(
    history: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    event: dict[str, Any] | None = None,
    expected: str = "complete",
) -> dict[str, Any]:
    tmp = Path.cwd().parent
    monkeypatch.setenv("GH_TOKEN", "fixture")
    mock = Mock(side_effect=[history["pr"], history["files"]])
    monkeypatch.setattr(intake, "github", mock)
    payload = event if event is not None else {"inputs": {"pr_number": "42"}}
    (tmp / "GITHUB_EVENT_PATH").write_text(json.dumps(payload))
    (tmp / "GITHUB_STEP_SUMMARY").write_text("")
    (tmp / "GITHUB_OUTPUT").write_text("")
    result = intake.main()
    report: dict[str, Any] = json.loads((tmp / "docs-intake.json").read_text())
    assert report["status"] == expected, report.get("reason")
    assert result == int(expected == "incomplete")
    outputs = (tmp / "GITHUB_OUTPUT").read_text().splitlines()
    assert outputs == [
        f"ready={str(expected == 'complete').lower()}",
        f"dry_run={str(report['dry_run']).lower()}",
    ]
    summary = (tmp / "GITHUB_STEP_SUMMARY").read_text()
    assert expected in summary
    assert f"Dry run `{report['dry_run']}`" in summary
    if expected == "complete":
        assert report["comparison"] in summary
    else:
        assert report["dry_run"] is True
        assert report["reason"] in summary
        assert "diff" not in report
    return report


@pytest.mark.parametrize(
    "notes", ["", "  ", "Compare 'high' & \"medium\"\n```\n# <img> $(id)"]
)
def test_notes_are_literal_and_outside_evidence(history, monkeypatch, notes):
    baseline = run(history, monkeypatch)
    event = {"inputs": {"pr_number": "42", "test_notes": notes}}
    assert run(history, monkeypatch, event) == baseline
    summary = (Path.cwd().parent / "GITHUB_STEP_SUMMARY").read_text()
    if notes.strip():
        assert f"### Test notes\n\n````\n{notes}\n````" in summary
        assert summary.index("### Test notes") < summary.index("GitHub reported")
    else:
        assert "### Test notes" not in summary


def test_manual_replay_after_branch_advances(history, monkeypatch):
    history["pr"]["base"]["ref"] = "main"
    report = run(history, monkeypatch)
    assert report == run(history, monkeypatch)
    assert report["dry_run"] is True
    assert report["workflow_sha"] == history["later"]
    assert report["checkout"] == {"sha": history["merge"], "clean": True}
    assert report["comparison"] == f"{history['base']}..{history['merge']}"
    assert report["pr"] == {
        "title": "Example",
        "description": "Description",
        "commits": 2,
        "author": "author",
        "url": "https://github.com/owner/repo/pull/42",
        "source": "feature",
        "target": "main",
        "head_sha": history["head"],
        "merge_sha": history["merge"],
        "changed_files": 5,
        "merged_at": "2026-10-01T12:00:00Z",
    }
    assert report["files"] == [
        {k: v for k, v in entry.items() if k != "patch"} for entry in history["files"]
    ]
    patch = report["diff"]["patch"]
    for text in (
        "+second line",
        "-old",
        "+new",
        "-remove",
        "rename from old",
        "rename to new name",
        "GIT binary patch",
    ):
        assert text in patch
    assert "unrelated" not in patch and "untracked" not in patch
    assert (Path.cwd() / "local").read_text() == "untracked\n"


def test_manual_dev_defaults_to_dry_run(history, monkeypatch):
    report = run(history, monkeypatch)
    assert report["requested_dry_run"] is True
    assert report["dry_run"] is True


@pytest.mark.parametrize("target", ["main", "dev-preview"])
def test_manual_override_cannot_enable_writes_outside_dev(history, monkeypatch, target):
    history["pr"]["base"]["ref"] = target
    history["pr"]["head"]["ref"] = "dev"
    monkeypatch.setenv("GITHUB_REF", "refs/heads/dev")
    event = {"inputs": {"pr_number": "42", "dry_run": "false"}}
    report = run(history, monkeypatch, event)
    assert report["requested_dry_run"] is False
    assert report["dry_run"] is True
    assert "merged outside `dev`" in intake.summary(report)


@pytest.mark.parametrize("merged", [True, False])
def test_manual_override_requires_complete_evidence(history, monkeypatch, merged):
    history["pr"].update(merged=merged, changed_files=6)
    event = {"inputs": {"pr_number": "42", "dry_run": "false"}}
    run(history, monkeypatch, event, "incomplete" if merged else "excluded")


def test_automatic_merge_checks_event_and_target(history, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    event = {"number": 42, "pull_request": {"merge_commit_sha": history["merge"]}}
    assert run(history, monkeypatch, event)["dry_run"] is False
    history["pr"]["base"]["ref"] = "main"
    run(history, monkeypatch, event, "incomplete")
    history["pr"]["base"]["ref"] = "dev"
    event["pull_request"]["merge_commit_sha"] = history["later"]
    run(history, monkeypatch, event, "incomplete")


@pytest.mark.parametrize("strategy", ["squash", "rebase"])
def test_single_parent_with_multiple_pr_commits(history, monkeypatch, strategy):
    sha = history["head"]
    if strategy == "squash":
        sha = (
            intake.git(
                Path.cwd(),
                "commit-tree",
                f"{sha}^{{tree}}",
                "-p",
                history["base"],
                "-m",
                "squash",
            )
            .decode()
            .strip()
        )
    history["pr"]["merge_commit_sha"] = sha
    history["pr"]["head"]["sha"] = "a" * 40
    history["pr"]["body"] = None
    report = run(
        history, monkeypatch, {"inputs": {"pr_number": "42", "dry_run": "false"}}
    )
    assert report["comparison"] == f"{history['base']}..{sha}"
    assert report["requested_dry_run"] is False
    assert report["dry_run"] is False
    assert report["pr"]["description"] is None


@pytest.mark.parametrize(
    "change", [{"merged": False}, {"labels": [{"name": intake.GENERATED_LABEL}]}]
)
def test_excluded_pr(history, monkeypatch, change):
    history["pr"].update(change)
    run(history, monkeypatch, expected="excluded")


def test_maintenance_scope(tmp_path):
    pr = {"user": {"login": "dependabot[bot]"}}
    files = [file("uv.lock", "modified", 1, 1)]
    assert intake.maintenance(tmp_path, pr, files, "")
    for name in (
        "doc-infrastructure/style-guide.md",
        ".agents/skills/wf-docs-impact/SKILL.md",
        ".github/workflows/ci.yml",
    ):
        assert not intake.maintenance(
            tmp_path, pr, [*files, file(name, "modified", 1, 1)], ""
        )
    pr["user"]["login"] = "human"
    assert not intake.maintenance(tmp_path, pr, files, "")


def test_only_fern_version_bumps_are_maintenance(monkeypatch, tmp_path):
    pr = {
        "user": {"login": "fern-bot[bot]"},
        "head": {"ref": "fern-autorelease/update"},
    }
    files = [file("fern/fern.config.json", "modified", 1, 1)]
    before = b'{"version":"1"}'
    monkeypatch.setattr(
        intake,
        "git",
        Mock(
            side_effect=[
                before,
                b'{"version":"2"}',
                before,
                b'{"version":"2","extra":true}',
            ]
        ),
    )
    assert intake.maintenance(tmp_path, pr, files, "old..new")
    assert not intake.maintenance(tmp_path, pr, files, "old..new")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("merge_commit_sha", None),
        ("merge_commit_sha", "f" * 40),
        ("merged_at", ""),
        ("number", 23),
        ("changed_files", 6),
        ("changed_files", 3001),
        ("head", {"ref": "wrong", "sha": "a" * 40}),
        ("base", {"ref": ""}),
        ("body", 123),
        ("labels", None),
        ("commits", 0),
    ],
)
def test_invalid_metadata_or_missing_history(history, monkeypatch, field, value):
    history["pr"][field] = value
    run(history, monkeypatch, expected="incomplete")


@pytest.mark.parametrize(
    "change",
    [
        {"filename": "wrong"},
        {"previous_filename": "wrong"},
        {"additions": 1},
        {"status": "added"},
        {"filename": "added"},
    ],
)
def test_file_discrepancy_blocks_processing(history, monkeypatch, change):
    history["files"][-1].update(change)
    run(history, monkeypatch, expected="incomplete")


@pytest.mark.parametrize("missing", [True, False])
def test_missing_and_truncated_diffs(history, monkeypatch, missing):
    original = intake.git

    def git(root, *args, **kwargs):
        result = original(root, *args, **kwargs)
        if "--binary" in args:
            return b"" if missing else result[: result.index(b"diff --git a/binary")]
        return result

    monkeypatch.setattr(intake, "git", git)
    report = run(history, monkeypatch, expected="incomplete")
    assert "diff" in report["reason"]


def test_pagination_and_missing_pages(monkeypatch):
    files = [file(str(n), "added", 1, 0) for n in range(101)]
    api = Mock(side_effect=[files[:100], files[100:], files[:100], []])
    monkeypatch.setattr(intake, "github", api)
    assert intake.pr_files(42, 101, "token") == files
    assert api.call_args.args[0] == "42/files?per_page=100&page=2"
    with pytest.raises(ValueError, match="Incomplete"):
        intake.pr_files(42, 101, "token")


def test_bad_input_and_unavailable_api(history, monkeypatch):
    run(history, monkeypatch, {"inputs": {"pr_number": "1/files"}}, "incomplete")
    history["pr"] = OSError("API unavailable")
    report = run(history, monkeypatch, expected="incomplete")
    assert "API unavailable" in report["reason"]


def test_ambiguous_single_parent_stops(history, monkeypatch):
    # Both candidate ranges modify one line of the same file.
    root = Path.cwd()
    (root / "local").unlink()
    (root / "code").write_text("intermediate\n")
    first = commit(root, history["later"])
    (root / "code").write_text("final\n")
    last = commit(root, first)
    history["pr"].update(merge_commit_sha=last, changed_files=1)
    history["files"] = [file("code", "modified", 1, 1)]
    report = run(history, monkeypatch, expected="incomplete")
    assert "Ambiguous" in report["reason"]


def test_dirty_checkout_blocks_processing(history, monkeypatch):
    original = intake.git

    def git(root, *args, **kwargs):
        result = original(root, *args, **kwargs)
        if args[0] == "checkout":
            (root / "unexpected").write_text("dirty")
        return result

    monkeypatch.setattr(intake, "git", git)
    assert "dirty" in run(history, monkeypatch, expected="incomplete")["reason"]


def test_missing_body_key_is_not_an_empty_description(history, monkeypatch):
    del history["pr"]["body"]
    assert "description" in run(history, monkeypatch, expected="incomplete")["reason"]


def test_workflow_contract():
    path = Path(__file__).resolve().parents[2] / ".github/workflows/docs-intake.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    assert workflow["on"]["pull_request"] == {"types": ["closed"], "branches": ["dev"]}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert inputs["dry_run"]["default"] == "true"
    assert inputs["pr_number"]["required"] == "true"
    assert workflow["permissions"] == {"contents": "read", "pull-requests": "read"}
    job = workflow["jobs"]["evidence"]
    assert "github.event.pull_request.merged == true" in job["if"]
    assert "github.event_name == 'workflow_dispatch'" in job["if"]
    assert job["steps"][0]["with"]["fetch-depth"] == "0"
    assert job["steps"][-1]["if"] == "always()"
