"""Offline Issue rendering, REST decisions and artifact provenance."""

import io
import json
import subprocess
import sys
import zipfile
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from scripts import docs_issue as job
from scripts import docs_issue_markdown as md
from scripts.docs_impact_models import ImpactAssessment
from scripts.docs_impact_run import Stop
from scripts.docs_issue_github import GitHub, manage

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/fixtures/docs-impact-pr-8.simulated.json"
REPO = "kemiblueoyes/python-rag-service"
SOURCE = md.Source(REPO, "Configure evaluation depth", 17, 1, None)
BOT = dict(login="github-actions[bot]", type="Bot", id=41898282)


@pytest.fixture
def assessment(monkeypatch):
    monkeypatch.setattr(md, "line_count", lambda rev, path: 1000)
    return json.loads(FIXTURE.read_text())


def proposal(data, source=SOURCE):
    return md.render(
        ImpactAssessment.model_validate(data), source, md.sha(json.dumps(data).encode())
    )


class SimulatedGitHub(GitHub):
    def __init__(self):
        super().__init__(REPO, dry=False)
        self.issues = []
        self.comments = []
        self.writes = []
        self.labels = [{"name": "documentation"}]

    def request(self, route, method="GET", data=None):
        if method != "GET":
            assert not self.dry
            self.writes.append((method, route))
        if route == "issues":
            result = dict(
                number=42,
                user=BOT,
                state="open",
                title=data["title"],
                body=data["body"],
                labels=self.labels.copy(),
            )
            self.issues.append(result)
        elif route.startswith("issues?"):
            assert "state=all" in route
            result = self.issues
        elif route.startswith("labels?"):
            result = self.labels
        elif route.startswith("issues/42/comments?"):
            result = self.comments
        elif route == "issues/42/comments":
            result = dict(user=BOT, body=data["body"])
            self.comments.append(result)
        else:
            assert route == "issues/42"
            result = self.issues[0]
            if method == "PATCH":
                assert set(data) == {"body"}
                result.update(data)
        return json.dumps(result).encode()


def test_render(assessment):
    first = assessment["findings"][0]
    second = deepcopy(first)
    second.update(
        id="F009", severity="P0", title="@team <script> [bad](https://bad) #42"
    )
    second["evidence"].update(
        documentation_missing=True,
        documentation=[],
        expected_locations=[
            dict(
                location="missing.md", reason="No guidance", surfaces_searched=["Guide"]
            )
        ],
    )
    second["change_type"] = "new page"
    second["recommended_change"].update(
        existing_updates=[],
        new_pages=[
            dict(
                purpose="Explain limits",
                content_type="guide",
                suggested_location="new.md",
                relationship="Related to dataset",
                rationale="New task",
            )
        ],
    )
    second["glossary_and_terminology"] = [
        dict(
            recommendation="Define depth", evidence=first["evidence"]["source_of_truth"]
        )
    ]
    assessment["findings"].append(second)
    p = proposal(assessment)
    assert p.title == "[Documentation] PR #8 — Configure evaluation depth"
    assert p.body.index("F009") < p.body.index("F001")
    for word in (
        "Documentation impact",
        "**What changed**",
        "Reader impact",
        "Documentation gap",
        "Recommended updates",
        "Supporting evidence",
        "Affected documentation",
        "Implementation",
        "Expected location",
        "Proposed guide",
        "Define depth",
        "Open questions",
        "Release note",
        "Unverified areas",
        "Changes requiring no documentation",
        "Checks skipped",
        "Checks performed",
        "Fully inspected",
        "Partially inspected",
        "Assessment details",
        "/actions/runs/17/attempts/1",
        f"/blob/{assessment['scope']['merged_revision']}/",
        "retrieval-evaluation.mdx#L129-L130",
        "<details>",
        "| Needed | P0 | Confirmed |",
    ):
        assert word in p.body
    for word in (
        "@team",
        "<script>",
        "https://bad",
        "#42",
        "/new.md",
        "/missing.md",
        "estimated_usd",
        "/example/",
    ):
        assert word not in p.body


@pytest.mark.parametrize(
    "mode", ["Needed", "Potentially needed", "release only", "Not needed"]
)
def test_decisions(assessment, mode, tmp_path):
    if mode == "Potentially needed":
        assessment["classification"] = mode
        assessment["findings"][0]["classification"] = mode
        assessment["release_note"]["recommendation"] = "not needed"
    elif mode in ("release only", "Not needed"):
        assessment["findings"] = []
        if mode == "Not needed":
            assessment["classification"] = mode
            assessment["release_note"]["recommendation"] = "not needed"
    p = proposal(assessment)
    api = SimulatedGitHub()
    api.dry = True
    path = tmp_path / "issue-preview.md"
    assert ("Would create" in job.publish(api, p, path)) == (mode != "Not needed")
    assert not api.writes and path.read_text() == p.body
    api.dry = False
    assert ("Created" in manage(api, p)) == (mode != "Not needed")
    assert len(api.writes) == int(mode != "Not needed")


def test_history_and_equivalence(assessment):
    api = SimulatedGitHub()
    old = proposal(assessment)
    manage(api, old)
    issue = api.issues[0]
    issue["labels"].append({"name": "manual"})
    issue["title"] = "Writer's title"
    api.comments.append(dict(user=dict(login="person"), body="Keep this"))
    assessment["scope"]["checkout_path"] = "/another/run"
    replay = proposal(assessment, replace(SOURCE, run=18))
    assert replay.body != old.body and replay.fingerprint == old.fingerprint
    assert "Skip" in manage(api, replay)
    assessment["findings"][0]["impact"] = "Changed impact"
    new = proposal(assessment)
    api.dry = True
    assert "Would archive" in manage(api, new) and len(api.writes) == 1
    api.dry = False
    assert "Updated" in manage(api, new)
    assert (
        api.comments[0]["body"] == "Keep this" and old.body in api.comments[1]["body"]
    )
    assert issue["body"] == new.body and issue["labels"][-1]["name"] == "manual"
    assert issue["title"] == "Writer's title"
    assert "Skip" in manage(api, new)
    assert len(api.writes) == 3
    issue["state"] = "closed"
    assert "closed" in manage(api, old)
    assert "Flag" in manage(api, replace(new, actionable=False))
    assert issue["state"] == "closed" and len(api.writes) == 3


@pytest.mark.parametrize(
    "conflict", ["human", "edited", "duplicate", "lost marker", "concurrent"]
)
def test_stop_safely(assessment, conflict, monkeypatch):
    api = SimulatedGitHub()
    p = proposal(assessment)
    manage(api, p)
    old = api.issues[0]
    if conflict == "human":
        old["user"] = dict(login="writer")
    elif conflict == "edited":
        old["body"] += "\\nHuman note"
    elif conflict == "duplicate":
        api.issues.append(deepcopy(old))
    elif conflict == "lost marker":
        old["body"] = "Human text"
    else:
        monkeypatch.setattr(api, "get", lambda route: dict(old, body="Concurrent edit"))
    assessment["findings"][0]["title"] = "Material change"
    with pytest.raises(Stop):
        manage(api, proposal(assessment))
    assert all(method != "PATCH" for method, _ in api.writes)
    assert len(api.issues) == (2 if conflict == "duplicate" else 1)


def test_limits_and_label(assessment, tmp_path):
    api = SimulatedGitHub()
    api.labels = []
    p = proposal(assessment)
    with pytest.raises(Stop, match="label"):
        manage(api, p)
    path = tmp_path / "issue-preview.md"
    huge = p.body + "x" * 65536
    with pytest.raises(Stop, match="65,536"):
        job.publish(api, replace(p, body=huge), path)
    assert not api.writes and path.read_text() == huge


def test_permissions_and_pagination(monkeypatch):
    api = GitHub(REPO, dry=True)
    mock = Mock(
        side_effect=[
            subprocess.CompletedProcess([], 0, b"[" + b"{}," * 99 + b"{}]"),
            subprocess.CompletedProcess([], 0, b'[{"number":42}]'),
            subprocess.CompletedProcess([], 1, b"", b"HTTP 403"),
        ]
    )
    monkeypatch.setattr(subprocess, "run", mock)
    with pytest.raises(Stop):
        api.request("issues", "POST", {})
    assert len(list(api.pages("issues"))) == 101
    assert "page=2" in mock.call_args.args[0][-1]
    api.dry = False
    with pytest.raises(Stop):
        api.request("labels", "POST", {})
    with pytest.raises(Stop, match="403"):
        api.request("issues", "POST", {"body": "user data"})


def test_local_preview(assessment, tmp_path, monkeypatch):
    output = tmp_path / "preview.md"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "docs_issue",
            "preview",
            str(FIXTURE),
            "--title",
            "Title",
            "--output",
            str(output),
        ],
    )
    assert job.main() == 0 and md.sha(FIXTURE.read_bytes()) in output.read_text()
    bad = tmp_path / "bad.json"
    with pytest.raises(FileNotFoundError):
        job.load_assessment(bad)
    bad.write_text("{}")
    with pytest.raises(Stop):
        job.load_assessment(bad)


def test_job_contract():
    workflow = yaml.load(
        (ROOT / ".github/workflows/docs-intake.yml").read_text(), Loader=yaml.BaseLoader
    )
    jobs = workflow["jobs"]
    job = jobs["issue"]
    assert job["needs"] == ["evidence", "impact"]
    assert job["permissions"] == {
        "contents": "read",
        "issues": "write",
        "actions": "read",
    }
    assert all(
        "write" not in j.get("permissions", {}).values()
        for k, j in jobs.items()
        if k != "issue"
    )
    assert job["concurrency"]["cancel-in-progress"] == "false"
    assert (
        "github.event.pull_request.number || inputs.pr_number"
        in job["concurrency"]["group"]
    )
    assert "needs.impact.result == 'success'" in job["if"]
    assert "needs.impact.outputs.executed == 'true'" in job["if"]
    assert "inputs.assessment_run_id == ''" in jobs["impact"]["if"]
    assert "needs.evidence.outputs.dry_run" in str(job)
    assert "environment" not in job and "OPENAI" not in str(job)
    assert "codex-action" not in str(job)
    assert "DOCS_IMPACT_ENABLED" not in str(job)
    assert "DOCS_ISSUE_ENABLED" not in str(jobs["impact"])
    step = next(s for s in job["steps"] if "GH_TOKEN" in s.get("env", {}))
    assert (
        step["env"]["DOCS_ISSUE_ENABLED"] == "${{ vars.DOCS_ISSUE_ENABLED || 'false' }}"
    )
    assert "DOCS_ISSUE_ENABLED" not in job["if"]


@pytest.mark.parametrize(
    "case",
    [
        "current",
        "replay",
        "untrusted",
        "foreign",
        "wrong pr",
        "bad merge",
        "invalid",
        "disabled",
        "corrupt",
        "expired",
        "failed",
        "stale",
        "incomplete",
        "diverged",
        "unsafe",
    ],
)
def test_artifacts(assessment, tmp_path, monkeypatch, case):
    rev = "a" * 40
    api = GitHub(REPO, dry=False)
    monkeypatch.setattr(job, "git", lambda *args: rev.encode())
    scope = assessment["scope"]
    env = dict(
        GITHUB_REPOSITORY=REPO,
        GITHUB_SHA=rev,
        GITHUB_RUN_ID="17",
        GITHUB_RUN_ATTEMPT="1",
        GITHUB_EVENT_NAME="workflow_dispatch",
        GITHUB_REF="refs/heads/dev",
        PR_NUMBER="8",
        DRY_RUN="false",
        IMPACT_ID="28",
        DOCS_ISSUE_ENABLED="true",
        SOURCE_RUN="17",
    )
    if case == "current":
        env["SOURCE_RUN"] = ""
    if case == "disabled":
        env["DOCS_ISSUE_ENABLED"] = "false"
    raw = dict(
        schema_version=1,
        status="complete",
        number=8,
        repository=REPO,
        comparison=scope["comparison_range"],
        checkout=dict(clean=True, sha=scope["merged_revision"]),
        pr=dict(
            title="Test",
            merged_at="date",
            url=scope["pr_url"],
            target="dev",
            source="feature",
            merge_sha=scope["merged_revision"],
            head_sha=rev,
            changed_files=11,
            description=None,
        ),
        diff=dict(encoding="utf-8", patch="patch"),
        files=[dict(filename=str(i)) for i in range(11)],
        dry_run=case == "unsafe",
        workflow_sha=rev,
        event="workflow_dispatch",
    )
    intake = tmp_path / "docs-intake.json"
    intake.write_text(json.dumps(raw))
    env["EVIDENCE_SHA256"] = md.sha(intake.read_bytes())
    record = dict(
        pr="8",
        run_id="17",
        attempt="1",
        workflow_sha=rev,
        status="validated",
        error=None,
        skill="wf-docs-impact",
        action_result="success",
        event="workflow_dispatch",
        merged_revision=scope["merged_revision"],
        started=1700000000,
        duration_seconds=15,
    )
    run = dict(
        id=17,
        path=".github/workflows/docs-intake.yml",
        head_sha=rev,
        head_branch="dev",
        status="completed",
        conclusion="success",
        event="workflow_dispatch",
        run_attempt=1,
        repository=dict(full_name=REPO),
        head_repository=dict(full_name=REPO),
    )
    if case == "untrusted":
        run["head_branch"] = "fork"
    if case == "foreign":
        run["head_repository"]["full_name"] = "not/ours"
    if case == "wrong pr":
        record["pr"] = "9"
    if case == "bad merge":
        record["merged_revision"] = rev
    if case == "failed":
        record["status"] = "failed"
    if case == "stale":
        run["conclusion"] = "cancelled"
    if case == "invalid":
        del assessment["release_note"]
    agent = {
        k: v for k, v in assessment.items() if k not in ("scope", "schema_version")
    }
    if case == "diverged":
        agent["findings"] = []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("assessment.json", json.dumps(assessment))
        z.writestr("execution.json", json.dumps(record))
        if case != "incomplete":
            z.writestr("conclusions.json", json.dumps(agent))
    archive = buf.getvalue()
    artifact = dict(
        id=28,
        workflow_run=dict(id=17, head_sha=rev),
        name="docs-impact-17-1",
        size_in_bytes=len(archive),
        expired=case == "expired",
        digest="sha256:" + md.sha(archive),
    )
    responses = {
        "actions/runs/17": run,
        "actions/artifacts/28": artifact,
        "actions/runs/17/artifacts?name=docs-impact-17-1": dict(
            total_count=1, artifacts=[artifact]
        ),
    }
    monkeypatch.setattr(api, "get", responses.__getitem__)
    monkeypatch.setattr(
        api,
        "request",
        Mock(return_value=archive + b"x" if case == "corrupt" else archive),
    )
    if case == "replay":
        # Exercise the hosted entry point, including validation and duplicate
        # detection. Only GitHub and the Git checkout are simulated.
        env.update(
            DOCS_IMPACT_ENABLED="false",
            RUNNER_TEMP=str(tmp_path),
            GITHUB_STEP_SUMMARY=str(tmp_path / "summary"),
        )
        (tmp_path / "verified").mkdir()
        intake.rename(tmp_path / "verified/docs-intake.json")
        simulated = SimulatedGitHub()

        def client(repository, *, dry):
            assert repository == REPO
            simulated.dry = dry
            return simulated

        monkeypatch.setattr(job, "GitHub", client)
        monkeypatch.setattr(simulated, "get", responses.__getitem__)
        request = simulated.request

        def route(path, method="GET", data=None):
            if path == "actions/artifacts/28/zip":
                assert method == "GET"
                return archive
            return request(path, method, data)

        monkeypatch.setattr(simulated, "request", route)
        env.pop("DOCS_ISSUE_ENABLED")
        assert job.hosted(env) == 0
        assert "Preview only" in (tmp_path / "summary").read_text()
        assert not simulated.writes
        env["DOCS_ISSUE_ENABLED"] = "true"
        assert job.hosted(env) == 0
        assert job.hosted(env) == 0
        assert simulated.writes == [("POST", "issues")]
        assert (
            simulated.issues[0]["body"] == (tmp_path / "issue-preview.md").read_text()
        )
    elif case == "current":
        result = job.verified(api, env, tmp_path, intake)
        assert result.actionable and "run 17" in result.body
    else:
        with pytest.raises((Stop, ValueError)):
            job.verified(api, env, tmp_path, intake)


def test_recover_interrupted_update(assessment, monkeypatch):
    api = SimulatedGitHub()
    old = proposal(assessment)
    manage(api, old)
    assessment["findings"][0]["impact"] = "Updated impact."
    new = proposal(assessment)
    request = api.request

    def interrupted(route, method="GET", data=None):
        if method == "PATCH":
            raise Stop("Interrupted")
        return request(route, method, data)

    with monkeypatch.context() as ctx:
        ctx.setattr(api, "request", interrupted)
        with pytest.raises(Stop, match="Interrupted"):
            manage(api, new)
    assert api.issues[0]["body"] == old.body
    assert len(api.comments) == 1
    assert "Updated" in manage(api, new)
    assert len(api.comments) == 1
    assert api.issues[0]["body"] == new.body


def test_display_only_changes(assessment):
    original = proposal(assessment)
    assessment["findings"][0]["impact"] += "  \n"
    assessment["scope"]["checkout_path"] = "/tmp/runner/new"
    other = proposal(assessment, replace(SOURCE, attempt=2))
    assert other.fingerprint == original.fingerprint
    assert other.body != original.body


def test_no_live_output_for_summary_only(assessment, tmp_path):
    api = SimulatedGitHub()
    p = replace(proposal(assessment), actionable=False)
    path = tmp_path / "issue-preview.md"
    assert "Skip" in job.publish(api, p, path)
    assert not path.exists() and not api.writes


def test_unknown_locations_and_unsafe_title(assessment, monkeypatch):
    monkeypatch.setattr(md, "line_count", lambda rev, path: 0)
    p = proposal(assessment, replace(SOURCE, title="@writer\nFixes #99 <tag>"))
    assert "location unverified" in p.body and "/blob/" not in p.body
    assert "@writer" not in p.title and "#99" not in p.title and "\n" not in p.title
    assert "<tag>" not in p.body


def test_hosted_failure_summary(tmp_path, monkeypatch):
    summary = tmp_path / "summary"
    env = dict(
        RUNNER_TEMP=str(tmp_path),
        GITHUB_STEP_SUMMARY=str(summary),
        GITHUB_REPOSITORY=REPO,
        DRY_RUN="true",
    )
    monkeypatch.setattr(job, "verified", Mock(side_effect=Stop("Untrusted run")))
    publish = Mock()
    monkeypatch.setattr(job, "publish", publish)
    assert job.hosted(env) == 1
    assert "Untrusted run" in summary.read_text()
    publish.assert_not_called()


@pytest.mark.parametrize("ai", ["true", "false"])
@pytest.mark.parametrize("issues", [None, "", "false", "TRUE", "true"])
@pytest.mark.parametrize("dry_run", ["true", "false"])
def test_issue_write_gate(ai, issues, dry_run):
    env = dict(DOCS_IMPACT_ENABLED=ai, DRY_RUN=dry_run)
    if issues is not None:
        env["DOCS_ISSUE_ENABLED"] = issues
    assert job.preview_only(env) == (issues != "true" or dry_run == "true")


def test_writer_summary_keeps_implementation_collapsed(assessment):
    finding = assessment["findings"][0]
    gap = "The guide says each run always returns five results."
    behavior = (
        "Readers can now choose how many results to evaluate. "
        "Reports show the selected limit."
    )
    finding["drift"] = f"{gap} {behavior}"
    refs = finding["evidence"]["source_of_truth"]
    refs[:] = [
        dict(refs[0], description=f"Implementation detail {i}.") for i in range(12)
    ]
    body = proposal(assessment).body
    visible, evidence = body.split("<details><summary>Supporting evidence</summary>")
    assert (
        f"**What changed**\n\n{behavior}\n\n**Documentation gap**\n\n{gap}" in visible
    )
    assert md.text(finding["impact"]) in visible
    assert md.text(finding["recommended_change"]["summary"]) in visible
    assert "Implementation detail" not in visible and "config.py" not in visible
    assert evidence.split("</details>")[0].count("Implementation detail") == 12


@pytest.mark.parametrize(
    "drift,expected",
    [
        (
            "Reports now include scores, but the guide omits them.",
            "Reports now include scores.",
        ),
        ("The guide omits the new setting.", "Users can choose a limit."),
    ],
)
def test_summary_preserves_mixed_or_gap_only_text(assessment, drift, expected):
    finding = assessment["findings"][0]
    finding["drift"] = drift
    finding["evidence"]["source_of_truth"][0]["description"] = (
        "Users can choose a limit. More detail. Another sentence."
    )
    body = proposal(assessment).body
    assert f"**What changed**\n\n{expected}\n\n**Documentation gap**\n\n{drift}" in body
