"""Check the committed workflow export without running n8n or sending alerts."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / "automation/n8n/workflows"
POLICIES = REPO / "automation/n8n/policies"
POLICY_FILE = "retrieval-quality-policy.json"
BASELINE_FILE = "approved-retrieval-baseline.json"
EXAMPLES = POLICIES / "examples"
EXAMPLE_POLICY = EXAMPLES / "example.retrieval-quality-policy.json"
EXAMPLE_BASELINE = EXAMPLES / "example.approved-retrieval-baseline.json"


def _indexing_workflow():
    return json.loads((WORKFLOWS / "rag-indexing-workflow.json").read_text())


def _nodes():
    return {node["name"]: node for node in _indexing_workflow()["nodes"]}


def _run_check_policy_files(directory: Path) -> dict:
    code = _nodes()["Check policy files"]["parameters"]["jsCode"]
    code = code.replace("'/opt/rag-policies'", json.dumps(str(directory)))
    wrapped = f"""
const $input = {{ all: () => [{{ json: {{}} }}] }};
function run() {{
{code}
}}
try {{
  run();
  console.log(JSON.stringify({{ ok: true }}));
}} catch (error) {{
  console.log(JSON.stringify({{ ok: false, message: error.message }}));
}}
"""
    result = subprocess.run(
        ["node", "-e", wrapped],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def _missing_names(message: str) -> list[str]:
    prefix = "Missing required files under "
    assert message.startswith(prefix)
    listed = message.split(": ", 1)[1].split(". ", 1)[0]
    return [name.strip() for name in listed.split(", ")]


def test_failed_evaluation_routes_to_existing_error_workflow():
    workflow = json.loads((WORKFLOWS / "rag-indexing-workflow.json").read_text())
    alerts = json.loads((WORKFLOWS / "failure-alerts.json").read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    status = nodes["Evaluation status"]
    assert status["type"] == "n8n-nodes-base.switch"
    rules = status["parameters"]["rules"]["values"]
    failed_outputs = [
        i
        for i, rule in enumerate(rules)
        if any(
            condition.get("rightValue") == "failed"
            for condition in rule["conditions"]["conditions"]
        )
    ]
    assert len(failed_outputs) == 1
    failed_index = failed_outputs[0]
    condition = rules[failed_index]["conditions"]["conditions"]
    assert len(condition) == 1
    assert condition[0]["leftValue"] == "={{ $json.status }}"
    assert condition[0]["operator"]["operation"] == "equals"
    destinations = workflow["connections"]["Evaluation status"]["main"][failed_index]
    assert [edge["node"] for edge in destinations] == ["Evaluation error"]
    error = nodes["Evaluation error"]
    assert error["type"] == "n8n-nodes-base.stopAndError"
    assert error.get("onError", "stopWorkflow") == "stopWorkflow"
    assert not error.get("continueOnFail", False)
    message = error["parameters"]["errorMessage"]
    for field in ("$json.job_id", "$json.error?.code", "$json.error?.message"):
        assert field in message
    assert not workflow["connections"].get("Evaluation error")
    assert workflow["settings"]["errorWorkflow"] == alerts["id"]
    alert_nodes = {node["name"]: node for node in alerts["nodes"]}
    assert alert_nodes["Error Trigger"]["type"] == "n8n-nodes-base.errorTrigger"
    assert (
        alerts["connections"]["Error Trigger"]["main"][0][0]["node"] == "Send a message"
    )


def test_policy_loading_uses_required_filenames_not_hardcoded_policy_id():
    workflow = _indexing_workflow()
    nodes = _nodes()
    prepare = nodes["Prepare quality rules"]["parameters"]["jsCode"]
    check = nodes["Check policy files"]["parameters"]["jsCode"]
    compare = nodes["Compare retrieval quality"]["parameters"]["jsCode"]

    assert "doc-landscape-retrieval-quality" not in prepare
    assert "doc-landscape-retrieval-quality" not in check
    assert "doc-landscape-retrieval-quality" not in compare
    assert POLICY_FILE in check
    assert BASELINE_FILE in check
    assert POLICY_FILE in prepare
    assert BASELINE_FILE in prepare
    assert "and/or" not in check
    assert "and/or" not in prepare
    assert "nonempty policy_id" in prepare
    assert "policy_id must be a nonempty string" in compare
    assert "writeFile" not in compare
    assert "writeFileSync" not in compare

    connections = workflow["connections"]
    assert connections["When clicking ‘Execute workflow’"]["main"][0][0]["node"] == (
        "Check policy files"
    )
    assert connections["Daily Job Trigger"]["main"][0][0]["node"] == (
        "Check policy files"
    )
    assert connections["Check policy files"]["main"][0][0]["node"] == (
        "Read policy files"
    )
    assert nodes["Read policy files"]["parameters"]["fileSelector"] == (
        "/opt/rag-policies/*.json"
    )


def test_empty_policy_directory_lists_both_required_filenames(tmp_path):
    result = _run_check_policy_files(tmp_path)
    assert result["ok"] is False
    assert "and/or" not in result["message"]
    assert _missing_names(result["message"]) == [POLICY_FILE, BASELINE_FILE]


def test_example_only_policy_directory_lists_both_required_filenames(tmp_path):
    shutil.copy(
        EXAMPLE_POLICY,
        tmp_path / "example.retrieval-quality-policy.json",
    )
    shutil.copy(
        EXAMPLE_BASELINE,
        tmp_path / "example.approved-retrieval-baseline.json",
    )
    result = _run_check_policy_files(tmp_path)
    assert result["ok"] is False
    assert _missing_names(result["message"]) == [POLICY_FILE, BASELINE_FILE]


@pytest.mark.parametrize("present", [POLICY_FILE, BASELINE_FILE])
def test_partial_policy_directory_lists_only_the_missing_filename(tmp_path, present):
    tmp_path.joinpath(present).write_text("{}", encoding="utf-8")
    missing = BASELINE_FILE if present == POLICY_FILE else POLICY_FILE
    result = _run_check_policy_files(tmp_path)
    assert result["ok"] is False
    assert _missing_names(result["message"]) == [missing]


def test_check_policy_files_accepts_required_working_files(tmp_path):
    tmp_path.joinpath(POLICY_FILE).write_text("{}", encoding="utf-8")
    tmp_path.joinpath(BASELINE_FILE).write_text("{}", encoding="utf-8")
    result = _run_check_policy_files(tmp_path)
    assert result == {"ok": True}


def _run_prepare_quality_rules(items: list[dict]) -> dict:
    code = _nodes()["Prepare quality rules"]["parameters"]["jsCode"]
    wrapped = f"""
const $input = {{ all: () => {json.dumps(items)} }};
function run() {{
{code}
}}
try {{
  const result = run();
  console.log(JSON.stringify({{ ok: true, result }}));
}} catch (error) {{
  console.log(JSON.stringify({{ ok: false, message: error.message }}));
}}
"""
    result = subprocess.run(
        ["node", "-e", wrapped],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def _parsed_item(name: str, document: dict) -> dict:
    return {"json": {"fileName": name, "document": document}}


def test_prepare_quality_rules_requires_nonempty_policy_id():
    items = [
        _parsed_item(
            POLICY_FILE,
            {
                "schema_version": 1,
                "policy_version": 1,
                "activation": {"configuration_verified": True},
            },
        ),
        _parsed_item(
            BASELINE_FILE,
            {
                "schema_version": 1,
                "policy_version": 1,
                "baseline_id": "deployment-baseline",
                "configuration_evidence": {
                    "verification_status": "recorded_settings_match"
                },
            },
        ),
    ]
    result = _run_prepare_quality_rules(items)
    assert result["ok"] is False
    assert result["message"] == f"{POLICY_FILE} must include a nonempty policy_id."


def test_prepare_quality_rules_accepts_deployment_policy_id():
    items = [
        _parsed_item(
            POLICY_FILE,
            {
                "schema_version": 1,
                "policy_id": "product-docs-retrieval-quality",
                "policy_version": 1,
                "activation": {"configuration_verified": True},
            },
        ),
        _parsed_item(
            BASELINE_FILE,
            {
                "schema_version": 1,
                "policy_version": 1,
                "baseline_id": "product-docs-v1-baseline",
                "configuration_evidence": {
                    "verification_status": "recorded_settings_match"
                },
            },
        ),
    ]
    result = _run_prepare_quality_rules(items)
    assert result["ok"] is True
    assert result["result"][0]["json"]["policy"]["policy_id"] == (
        "product-docs-retrieval-quality"
    )


def test_example_policy_files_are_shipped_without_workstation_paths():
    policy_path = EXAMPLE_POLICY
    baseline_path = EXAMPLE_BASELINE
    assert not (POLICIES / "example.retrieval-quality-policy.json").exists()
    assert not (POLICIES / "example.approved-retrieval-baseline.json").exists()
    assert policy_path.is_file()
    assert baseline_path.is_file()
    policy = json.loads(policy_path.read_text())
    baseline = json.loads(baseline_path.read_text())
    combined = policy_path.read_text() + baseline_path.read_text()
    assert "/Users/" not in combined
    assert "report_reference" not in baseline
    assert "path" not in baseline.get("configuration_evidence", {})
    assert "worktree" not in baseline.get("configuration_evidence", {})
    assert "report_paths" not in baseline.get("configuration_evidence", {})
    assert policy["baseline_file"] == BASELINE_FILE
    assert policy["activation"]["configuration_verified"] is True
    assert (
        baseline["configuration_evidence"]["verification_status"]
        == "recorded_settings_match"
    )


def test_working_policy_filenames_are_gitignored():
    gitignore = (REPO / ".gitignore").read_text()
    assert f"automation/n8n/policies/{POLICY_FILE}" in gitignore
    assert f"automation/n8n/policies/{BASELINE_FILE}" in gitignore
    assert "automation/n8n/policies/evidence/*" in gitignore
    assert "!automation/n8n/policies/evidence/.gitkeep" in gitignore
    assert (POLICIES / "evidence" / ".gitkeep").is_file()


def test_workflow_export_has_no_doc_landscape_policy_id_or_evidence_paths():
    export = (WORKFLOWS / "rag-indexing-workflow.json").read_text()
    assert "doc-landscape-retrieval-quality" not in export
    assert "doc-landscape-v1.7-initial-retrieval.json" not in export
    assert "doc-landscape-v1.7-configuration-job.json" not in export
    assert "/Users/" not in export
    prepare = _nodes()["Prepare quality rules"]["parameters"]["jsCode"]
    assert "Copying the example files is not sufficient" in prepare


def test_prepare_quality_rules_rejects_unverified_configuration():
    items = [
        _parsed_item(
            POLICY_FILE,
            {
                "schema_version": 1,
                "policy_id": "product-docs-retrieval-quality",
                "policy_version": 1,
                "activation": {"configuration_verified": False},
            },
        ),
        _parsed_item(
            BASELINE_FILE,
            {
                "schema_version": 1,
                "policy_version": 1,
                "baseline_id": "product-docs-v1-baseline",
            },
        ),
    ]
    result = _run_prepare_quality_rules(items)
    assert result["ok"] is False
    assert "Copying the example files is not sufficient" in result["message"]


def test_prepare_quality_rules_ignores_example_files_when_working_files_exist():
    items = [
        _parsed_item(
            "example.retrieval-quality-policy.json",
            {"schema_version": 1, "policy_id": "doc-landscape-retrieval-quality"},
        ),
        _parsed_item(
            POLICY_FILE,
            {
                "schema_version": 1,
                "policy_id": "product-docs-retrieval-quality",
                "policy_version": 1,
                "activation": {"configuration_verified": True},
            },
        ),
        _parsed_item(
            BASELINE_FILE,
            {
                "schema_version": 1,
                "policy_version": 1,
                "baseline_id": "product-docs-v1-baseline",
                "configuration_evidence": {
                    "verification_status": "recorded_settings_match"
                },
            },
        ),
    ]
    result = _run_prepare_quality_rules(items)
    assert result["ok"] is True
    loaded = result["result"][0]["json"]
    assert loaded["policy"]["policy_id"] == "product-docs-retrieval-quality"
    assert loaded["baseline"]["baseline_id"] == "product-docs-v1-baseline"
