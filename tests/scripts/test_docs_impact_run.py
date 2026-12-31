"""Offline workflow tests. No Codex process, API credentials or paid requests."""

import hashlib
import json
import re
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from scripts import docs_impact_run as job
from scripts import docs_intake as intake

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def run(tmp_path, monkeypatch, request):
    manual = getattr(request, "param", "workflow_dispatch") == "workflow_dispatch"
    source = tmp_path / "trusted"
    source.mkdir()
    monkeypatch.chdir(source)

    def git(*args):
        return intake.git(source, *args).decode().strip()

    git("init", "-q")
    git("config", "user.name", "Offline")
    git("config", "user.email", "offline@example.org")
    revisions = []
    for name in ("base", "merge", "later"):
        (source / "data").write_text(name + "\n")
        git("add", "data")
        git("commit", "-qm", name)
        revisions.append(git("rev-parse", "HEAD"))
    base, merge, later = revisions
    env = dict(
        GITHUB_WORKSPACE=str(tmp_path),
        RUNNER_TEMP=str(tmp_path),
        GITHUB_OUTPUT=str(tmp_path / "outputs"),
        GITHUB_STEP_SUMMARY=str(tmp_path / "summary"),
        GITHUB_REPOSITORY="kemiblueoyes/python-rag-service",
        GITHUB_SHA=later,
        GITHUB_REF="refs/heads/test/docs-workflow" if manual else "refs/heads/dev",
        GITHUB_RUN_NUMBER="21",
        GITHUB_RUN_ATTEMPT="1",
        GITHUB_EVENT_NAME="workflow_dispatch" if manual else "pull_request",
        GITHUB_SERVER_URL="https://github.com",
        GITHUB_RUN_ID="111",
        IMPACT_MODEL="gpt-5.4-mini",
        IMPACT_EFFORT="medium",
        TEST_NOTES="",
        PR_NUMBER="8",
        ENABLED="true",
        HAS_KEY="true",
        GATE_RESULT="success",
        ACTION_RESULT="success",
    )
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    report = dict(
        schema_version=1,
        repository=env["GITHUB_REPOSITORY"],
        event=env["GITHUB_EVENT_NAME"],
        workflow_sha=later,
    )
    pr = dict(
        merged=True,
        number=8,
        title="Simulated",
        body=None,
        labels=[],
        html_url="https://github.com/kemiblueoyes/python-rag-service/pull/8",
        head=dict(ref="feature", sha=merge),
        base=dict(ref="dev"),
        commits=1,
        merge_commit_sha=merge,
        merged_at="2026-12-27T00:00:00Z",
        user=dict(login="writer"),
        changed_files=1,
    )
    files = [dict(filename="data", status="modified", additions=1, deletions=1)]
    monkeypatch.setattr(intake, "github", Mock(side_effect=[pr, files]))
    event = (
        {"inputs": {"pr_number": "8"}}
        if manual
        else {"number": 8, "pull_request": {"merge_commit_sha": merge}}
    )
    intake.collect(report, event, "dummy")
    assert report["comparison"] == base + ".." + merge
    path = tmp_path / "evidence/docs-intake.json"
    path.parent.mkdir()

    def save():
        path.write_text(json.dumps(report))
        monkeypatch.setenv(
            "EVIDENCE_SHA256", hashlib.sha256(path.read_bytes()).hexdigest()
        )
        monkeypatch.setenv("DRY_RUN", str(report["dry_run"]).lower())
        monkeypatch.setenv("GITHUB_EVENT_NAME", report["event"])

    save()
    data = (ROOT / "tests/fixtures/docs-impact-pr-8.simulated.json").read_text()
    old = json.loads(data)["scope"]["merged_revision"]
    agent = json.loads(data.replace(old, merge))
    del agent["scope"], agent["schema_version"]
    return report, save, agent


def finish(tmp_path, agent=None, code=0):
    output = tmp_path / "results"
    if agent is not None:
        (output / "conclusions.json").write_text(
            agent if isinstance(agent, str) else json.dumps(agent)
        )
    assert job.main("finish") == code
    assert (output / "assessment.json").exists() == (code == 0 and agent is not None)
    return json.loads((output / "execution.json").read_text()), (
        tmp_path / "summary"
    ).read_text()


@pytest.mark.parametrize("run", ["workflow_dispatch", "pull_request"], indirect=True)
def test_trigger_and_assembly(run, tmp_path):
    report, _, agent = run
    manual = report["event"] == "workflow_dispatch"
    assert job.main("prepare") == 0
    assert (tmp_path / "outputs").read_text() == "execute=true\n"
    assert (tmp_path / "product/data").read_text() == "merge\n"
    agent["release_note"]["unresolved_questions"] = ["What about <img src=x>?"]
    result, summary = finish(tmp_path, agent)
    assert result["test_notes"] == "" and result["effort"] == "medium"
    assert result["dry_run"] is manual and result["status"] == "validated"
    assert result["estimated_usd"] is None and result["workflow_retries"] == 0
    assert result["usage"] is None and result["duration_seconds"] >= 0
    assert "Estimated cost — unavailable" in summary
    assert "CLI token totals — unavailable" in summary
    assert "Run ID 111" in summary and "Dry runs still incur API charges" in summary
    saved = json.loads((tmp_path / "results/assessment.json").read_text())
    scope = saved.pop("scope")
    assert scope["checkout_revision"] == report["pr"]["merge_sha"]
    assert not scope["local_modifications"]
    assert saved.pop("schema_version") == 1 and saved == agent
    assert all(
        word in summary
        for word in ("F001", "Release note", "Coverage", "Update", "&lt;img")
    )
    assert "<img" not in summary


@pytest.mark.parametrize("classification", ["Needed", "Not needed"])
def test_no_findings(run, tmp_path, classification):
    agent = run[2]
    agent.update(classification=classification, findings=[])
    if classification == "Not needed":
        agent["release_note"]["recommendation"] = "not needed"
        agent["no_documentation_impact"] = [
            dict(change="Refactor", justification="No behavior change")
        ]
    assert job.main("prepare") == 0
    _, text = finish(tmp_path, agent)
    assert ("No further documentation work" in text) == (classification == "Not needed")
    if classification == "Not needed":
        assert "No behavior change" in text


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "checksum",
        "incomplete",
        "excluded",
        "wrong",
        "dry",
        "metadata",
        "files",
        "patch",
    ],
)
def test_invalid_evidence(run, tmp_path, kind):
    report, save, _ = run
    path = tmp_path / "evidence/docs-intake.json"
    if kind == "missing":
        path.unlink()
    elif kind == "checksum":
        path.write_text("{}")
    else:
        if kind == "wrong":
            report["workflow_sha"] = "0" * 40
        elif kind == "dry":
            report["pr"]["target"] = "main"
            report["dry_run"] = False
        elif kind == "files":
            report["files"] = []
        elif kind == "patch":
            report["diff"]["patch"] = ""
        elif kind == "metadata":
            del report["pr"]["title"]
        else:
            report["status"] = kind
        save()
    assert job.main("prepare") == 1
    assert not (tmp_path / "outputs").exists()


@pytest.mark.parametrize(
    "kind",
    [
        "dirty",
        "revision",
        "malformed",
        "missing",
        "extra",
        "classification",
        "timeout",
        "temporary",
        "changed",
    ],
)
def test_fail_closed(run, tmp_path, monkeypatch, kind):
    agent = run[2]
    assert job.main("prepare") == 0
    if kind == "dirty":
        (tmp_path / "product/untracked").touch()
    elif kind == "revision":
        intake.git(tmp_path / "product", "checkout", "--detach", "HEAD^")
    elif kind == "malformed":
        agent = "{"
    elif kind == "missing":
        agent = None
    elif kind == "extra":
        agent["reviewer"] = "test"
    elif kind == "classification":
        agent["findings"] = []
        agent["release_note"]["recommendation"] = "not needed"
    elif kind == "changed":
        original = job.impact.assemble

        def changed(*args):
            result = original(*args)
            result.findings[0].title = "Different"
            return result

        monkeypatch.setattr(job.impact, "assemble", changed)
    else:
        monkeypatch.setenv(
            "ACTION_RESULT", "cancelled" if kind == "timeout" else "failure"
        )
    report, text = finish(tmp_path, agent, 1)
    assert report["status"] == "failed" and "unsuccessful" in text
    assert (
        report["workflow_retries"] == 0 and "No further documentation work" not in text
    )
    if agent is not None:
        assert (tmp_path / "results/conclusions.json").is_file()


@pytest.mark.parametrize("enabled", [None, "false"])
def test_disabled(run, tmp_path, monkeypatch, enabled):
    if enabled is None:
        monkeypatch.delenv("ENABLED")
    else:
        monkeypatch.setenv("ENABLED", enabled)
    monkeypatch.setenv("HAS_KEY", "false")
    assert job.main("prepare") == 0
    assert not (tmp_path / "outputs").exists()
    monkeypatch.setenv("TEST_NOTES", "Disabled baseline")
    report, text = finish(tmp_path)
    assert report["test_notes"] == "Disabled baseline"
    assert report["status"] == "disabled" and "disabled" in text


@pytest.mark.parametrize(
    "key,value,message",
    [
        ("HAS_KEY", "false", "DOCS_OPENAI_API_KEY"),
        ("IMPACT_MODEL", "unknown", "Unsupported model"),
        ("GITHUB_REF", "refs/heads/main", "trusted branch"),
        ("GITHUB_REF", "refs/heads/feature", "trusted branch"),
        ("GITHUB_REF", "refs/tags/dev", "trusted branch"),
    ],
)
def test_configuration_blocks_execution(
    run, tmp_path, monkeypatch, key, value, message
):
    monkeypatch.setenv(key, value)
    assert job.main("prepare") == 1
    assert not (tmp_path / "outputs").exists()
    monkeypatch.setenv("GATE_RESULT", "failure")
    report, summary = finish(tmp_path, code=1)
    assert report["status"] == "failed" and message in report["error"]
    assert "unsuccessful" in summary


def test_repeat_manual_replay(run, tmp_path, monkeypatch):
    # Separate runner directories for two dispatches and a user-initiated rerun.
    for number, run_id, attempt in [
        ("21", "111", "1"),
        ("22", "112", "1"),
        ("22", "112", "2"),
    ]:
        work = tmp_path / f"{run_id}-{attempt}"
        (work / "evidence").mkdir(parents=True)
        evidence = Path("evidence/docs-intake.json")
        (work / evidence).write_bytes((tmp_path / evidence).read_bytes())
        monkeypatch.setenv("GITHUB_WORKSPACE", str(work))
        monkeypatch.setenv("GITHUB_OUTPUT", str(work / "outputs"))
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(work / "summary"))
        monkeypatch.setenv("GITHUB_RUN_NUMBER", number)
        monkeypatch.setenv("GITHUB_RUN_ID", run_id)
        monkeypatch.setenv("GITHUB_RUN_ATTEMPT", attempt)
        assert job.main("prepare") == 0
        assert (work / "outputs").read_text() == "execute=true\n"
        report, _ = finish(work, run[2])
        assert report["status"] == "validated" and report["dry_run"]
        assert report["pr"] == "8" and report["attempt"] == attempt
        assert report["run_id"] == run_id and report["workflow_retries"] == 0


def test_usage_report(run, tmp_path):
    assert job.main("prepare") == 0
    sessions = tmp_path / "impact-codex/sessions"
    sessions.mkdir(parents=True)
    counts = dict(input_tokens=2000, cached_input_tokens=1000, output_tokens=1000)
    event = dict(
        type="event_msg",
        payload=dict(type="token_count", info=dict(total_token_usage=counts)),
    )
    (sessions / "one.jsonl").write_text(json.dumps(event))
    report, summary = finish(tmp_path, run[2])
    assert report["usage"] == counts and report["estimated_usd"] == 0.005325
    assert "2000 input (1000 cached), 1000 output" in summary
    assert "Estimated cost — USD 0.005325" in summary


def astra_event(inputs, *, prior=0):
    request = dict(
        input_tokens=inputs,
        cached_input_tokens=1000,
        cache_write_input_tokens=1000,
        output_tokens=1000,
    )
    totals = {k: v * (prior + 1) for k, v in request.items()}
    return dict(total_token_usage=totals, last_token_usage=request)


def write_usage(home, *samples):
    sessions = home / "sessions"
    sessions.mkdir(parents=True)
    with (sessions / "one.jsonl").open("w") as stream:
        for info in samples:
            event = dict(type="event_msg", payload=dict(type="token_count", info=info))
            print(json.dumps(event), file=stream)


@pytest.mark.parametrize(("inputs", "cost"), [(272000, 2.2104), (272001, 4.400816)])
def test_astra_report(run, tmp_path, monkeypatch, inputs, cost):
    monkeypatch.setenv("IMPACT_MODEL", "gpt-6.3-astra")
    monkeypatch.setenv("IMPACT_EFFORT", "high")
    assert job.main("prepare") == 0
    write_usage(tmp_path / "impact-codex", astra_event(inputs))
    report, summary = finish(tmp_path, run[2])
    assert report["model"] == "gpt-6.3-astra" and report["effort"] == "high"
    assert report["estimated_usd"] == cost
    assert report["usage"]["cache_write_input_tokens"] == 1000
    assert "1000 input tokens written to cache" in summary
    assert "30-minute" in report["usage_warning"] and "12-hour" in summary


def test_astra_context_is_per_request(tmp_path):
    first = astra_event(272000)
    write_usage(tmp_path, first, first, astra_event(272000, prior=1))
    report = job.usage(tmp_path, "gpt-6.3-astra")
    assert report["estimated_usd"] == 4.4208
    assert report["usage"]["input_tokens"] == 544000


@pytest.mark.parametrize("problem", ["missing", "gap", "overlap", "invalid"])
def test_astra_incomplete_telemetry(tmp_path, problem):
    event = astra_event(1999 if problem == "overlap" else 3000)
    if problem == "missing":
        del event["total_token_usage"]["cache_write_input_tokens"]
    elif problem == "gap":
        del event["last_token_usage"]
    elif problem == "invalid":
        event["last_token_usage"]["cache_write_input_tokens"] = -1
    write_usage(tmp_path, event)
    report = job.usage(tmp_path, "gpt-6.3-astra")
    assert report.get("estimated_usd") is None
    assert "incomplete" in report["usage_warning"]
    assert report["usage"]["cached_input_tokens"] == 1000


def test_existing_model_rates(tmp_path):
    counts = dict(input_tokens=2000, cached_input_tokens=1000, output_tokens=1000)
    write_usage(tmp_path, dict(total_token_usage=counts))
    assert job.usage(tmp_path, "gpt-5.4")["estimated_usd"] == 0.01775
    assert job.usage(tmp_path, "gpt-5.4-mini")["estimated_usd"] == 0.005325


def test_usage(tmp_path):
    sessions = tmp_path / "sessions"
    sessions.mkdir()

    def line(n):
        tokens = dict(input_tokens=n, cached_input_tokens=0, output_tokens=1000)
        return (
            json.dumps(
                dict(
                    type="event_msg",
                    payload=dict(
                        type="token_count", info=dict(total_token_usage=tokens)
                    ),
                )
            )
            + "\n"
        )

    (sessions / "one.jsonl").write_text(line(1000) + line(2000))
    assert job.usage(tmp_path, "gpt-5.4-mini")["estimated_usd"] == 0.006
    (sessions / "two.jsonl").touch()
    assert job.usage(tmp_path, "gpt-5.4-mini") == {}


def test_manual_notes_only_in_final_report(run, tmp_path, monkeypatch):
    notes = "Compare 'high' & \"medium\"\n```\n# <img> $(id)"
    monkeypatch.setenv("IMPACT_EFFORT", "high")
    assert job.main("prepare") == 0
    assert "test_notes" not in (tmp_path / "results/execution.json").read_text()
    monkeypatch.setenv("TEST_NOTES", notes)
    report, summary = finish(tmp_path, run[2])
    assert report["test_notes"] == notes
    assert report["effort"] == "high" and "Effort high" in summary
    assert "Compare" not in (tmp_path / "results/assessment.json").read_text()


def test_run_name_and_manual_inputs():
    workflow = yaml.load(
        (ROOT / ".github/workflows/docs-intake.yml").read_text(), Loader=yaml.BaseLoader
    )
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert list(inputs) == ["pr_number", "dry_run", "test_notes", "assessment_run_id"]
    assert inputs["test_notes"] == {
        "description": "Test notes (optional)",
        "type": "string",
        "required": "false",
        "default": "",
    }
    assert workflow["run-name"] == (
        "PR #${{ github.event.pull_request.number || inputs.pr_number }} — "
        "${{ inputs.assessment_run_id && format('Issue replay from run {0}', "
        "inputs.assessment_run_id) || vars.DOCS_IMPACT_ENABLED == 'true' && "
        "format('{0} — {1}', vars.DOCS_IMPACT_MODEL || 'gpt-5.4-mini', "
        "vars.DOCS_IMPACT_EFFORT || 'medium') || 'AI disabled' }}"
    )


def test_action_contract():
    workflow = yaml.load(
        (ROOT / ".github/workflows/docs-intake.yml").read_text(), Loader=yaml.BaseLoader
    )
    job = workflow["jobs"]["impact"]
    assert job["needs"] == "evidence"
    assert "concurrency" not in job
    assert set(re.findall(r"refs/heads/[a-z/-]+", job["if"])) == {
        "refs/heads/dev",
        "refs/heads/test/docs-workflow",
    }
    assert job["environment"] == "docs-impact"
    assert "gpt-5.4-mini" in job["env"]["IMPACT_MODEL"]
    gate = next(step for step in job["steps"] if step.get("id") == "gate")
    assert set(gate["env"]) == {"ENABLED", "HAS_KEY"}
    assert "vars.DOCS_IMPACT_ENABLED" in gate["env"]["ENABLED"]
    assert "secrets.DOCS_OPENAI_API_KEY" in gate["env"]["HAS_KEY"]
    assert "result == 'success'" in job["if"] and "ready == 'true'" in job["if"]
    assert job["permissions"] == {"contents": "read"}
    assert "needs.evidence.outputs.dry_run" in job["env"]["DRY_RUN"]
    actions = [s for j in workflow["jobs"].values() for s in j["steps"] if "uses" in s]
    assert all(re.search("@[a-f0-9]{40}$", s["uses"]) for s in actions)
    (codex,) = [s for s in actions if s["uses"].startswith("openai/codex-action@")]
    assert codex["if"] == "steps.gate.outputs.execute == 'true'"
    assert job["env"]["IMPACT_EFFORT"] == "${{ vars.DOCS_IMPACT_EFFORT || 'medium' }}"
    assert codex["with"]["codex-version"] == "0.177.3"
    assert codex["with"]["model"] == "${{ env.IMPACT_MODEL }}"
    assert codex["with"]["effort"] == "${{ env.IMPACT_EFFORT }}"
    steps = job["steps"]
    finalize = steps[steps.index(codex) + 1]
    assert finalize["env"]["TEST_NOTES"] == "${{ inputs.test_notes || '' }}"
    assert "test_notes" not in json.dumps(steps[: steps.index(finalize)]).lower()
    assert "test_notes" not in json.dumps(job["env"]).lower()
    prompt = ROOT / "doc-infrastructure/agentic-workflow/impact-prompt.md"
    assert "test_notes" not in prompt.read_text().lower()
    assert codex["with"]["permission-profile"] == ":read-only"
    assert codex["with"]["safety-strategy"] == "drop-sudo"
    assert codex["with"]["output-schema-file"].endswith(
        "wf-docs-impact.agent.v1.schema.json"
    )
    assert codex["with"]["output-file"].endswith("/results/conclusions.json")
    assert codex["with"]["working-directory"].endswith("/trusted")
    assert (
        "PR #8"
        not in (
            ROOT / "doc-infrastructure/agentic-workflow/impact-prompt.md"
        ).read_text()
    )
