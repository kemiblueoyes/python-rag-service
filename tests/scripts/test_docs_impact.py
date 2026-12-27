"""Simulated assessments based on PR #8. No live providers or approval records."""

import json
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts import docs_impact as impact
from scripts.docs_impact_models import ImpactAssessment, ImpactConclusions
from scripts.docs_intake import git

EXAMPLE = Path(__file__).parents[1] / "fixtures/docs-impact-pr-8.simulated.json"


@pytest.fixture
def report():
    return json.loads(EXAMPLE.read_text())


@pytest.fixture
def intake(report):
    """Simulated projection of a complete Phase 2B.1 artifact."""
    scope = report["scope"]
    return {
        "schema_version": 1,
        "status": "complete",
        "number": 8,
        "repository": "kemiblueoyes/python-rag-service",
        "pr": {
            "url": scope["pr_url"],
            "target": "dev",
            "merge_sha": scope["merged_revision"],
            "changed_files": 11,
        },
        "checkout": {"sha": scope["merged_revision"], "clean": True},
        "comparison": scope["comparison_range"],
        "files": [{"filename": f"file-{n}"} for n in range(11)],
        "diff": {"encoding": "utf-8", "patch": "diff --git a/file-0 b/file-0\n"},
        "dry_run": True,
    }


def test_schema_files_and_closed_agent_objects(tmp_path, monkeypatch):
    assert impact.main(["schema", "--check"]) == 0
    schema = ImpactConclusions.model_json_schema()
    assert "scope" not in schema["properties"]
    assert "schema_version" not in schema["properties"]
    for obj in [schema, *schema["$defs"].values()]:
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])
    monkeypatch.setattr(impact, "SCHEMAS", tmp_path)
    assert impact.main(["schema"]) == 0
    for name, contents in impact.schema_files().items():
        path = tmp_path / name
        path.write_text("{}")
        assert impact.main(["schema", "--check"]) == 1
        assert path.read_text() == "{}"
        path.write_text(contents)


def test_complete_example_and_scope(report, intake):
    assessment = ImpactAssessment.model_validate(report)
    assert assessment.model_dump() == report
    impact.verify_scope(assessment, impact.Intake.model_validate(intake), None)
    assert impact.main(["validate", str(EXAMPLE)]) == 0


@pytest.mark.parametrize("kind", ["new page", "both"])
def test_missing_documentation_and_terminology(report, kind):
    finding = report["findings"][0]
    finding["change_type"] = kind
    evidence = finding["evidence"]
    evidence["documentation_missing"] = True
    evidence["expected_locations"] = [
        {
            "location": "evaluate/",
            "reason": "Readers compare runs here.",
            "surfaces_searched": ["evaluate/", "reference/"],
        }
    ]
    change = finding["recommended_change"]
    if kind == "new page":
        change["existing_updates"] = []
        evidence["documentation"] = []
    change["new_pages"] = [
        {
            "purpose": "Compare runs",
            "content_type": "guide",
            "suggested_location": "evaluate/",
            "relationship": "Links to the metrics guide.",
            "rationale": "Comparing two runs is a separate task.",
        }
    ]
    finding["glossary_and_terminology"] = [
        {
            "recommendation": "Define evaluation depth.",
            "evidence": evidence["source_of_truth"][:1],
        }
    ]
    ImpactAssessment.model_validate(report)
    for obj, key in [
        (evidence["expected_locations"][0], "surfaces_searched"),
        (evidence, "expected_locations"),
        (change, "new_pages"),
        (finding["glossary_and_terminology"][0], "evidence"),
    ]:
        value = obj[key]
        obj[key] = []
        with pytest.raises(ValidationError, match=key):
            ImpactAssessment.model_validate(report)
        obj[key] = value


def test_potential_impact_and_uncertain_note(report):
    report["classification"] = "Potentially needed"
    finding = report["findings"][0]
    finding.update(classification="Potentially needed", confidence="unverified")
    note = report["release_note"]
    note.update(
        recommendation="uncertain",
        uncertainty="The intended audience is unclear.",
        unresolved_questions=["Who runs these commands?"],
    )
    ImpactAssessment.model_validate(report)
    note["uncertainty"] = None
    with pytest.raises(ValidationError, match="uncertainty"):
        ImpactAssessment.model_validate(report)


@pytest.mark.parametrize("model", [ImpactConclusions, ImpactAssessment])
@pytest.mark.parametrize(
    ("finding", "recommendation", "valid"),
    [
        (None, "not needed", False),
        (None, "uncertain", False),
        (None, "needed", True),
        ("Potentially needed", "not needed", False),
        ("Potentially needed", "uncertain", False),
        ("Potentially needed", "needed", True),
        ("Needed", "not needed", True),
        ("Needed", "uncertain", True),
        ("Needed", "needed", True),
    ],
)
def test_needed_requires_actionable_work(report, model, finding, recommendation, valid):
    if model is ImpactConclusions:
        del report["scope"], report["schema_version"]
    report["classification"] = "Needed"
    if finding is None:
        report["findings"] = []
    else:
        report["findings"][0]["classification"] = finding
    report["release_note"]["recommendation"] = recommendation
    if recommendation == "uncertain":
        report["release_note"]["uncertainty"] = "The intended audience is unclear."

    if valid:
        model.model_validate(report)
    else:
        with pytest.raises(ValidationError, match="requires a 'Needed' finding or"):
            model.model_validate(report)


def test_release_note_only_and_no_impact(report):
    report.update(findings=[], no_documentation_impact=[])
    assert (
        ImpactAssessment.model_validate(report).release_note.recommendation == "needed"
    )
    report["classification"] = "Not needed"
    with pytest.raises(ValidationError, match="release_note"):
        ImpactAssessment.model_validate(report)
    report["release_note"].update(
        recommendation="not needed", justification="Internal refactor."
    )
    with pytest.raises(ValidationError, match="no_documentation_impact"):
        ImpactAssessment.model_validate(report)
    report["no_documentation_impact"] = [
        {
            "change": "Rename a helper",
            "justification": "The command behaves identically.",
        }
    ]
    ImpactAssessment.model_validate(report)


def test_ids_are_unique_and_stable(report):
    second = deepcopy(report["findings"][0])
    report["findings"].append(second)
    with pytest.raises(ValidationError, match="duplicate finding id F001"):
        ImpactAssessment.model_validate(report)
    second["id"] = "F003"
    report["findings"].reverse()
    parsed = ImpactAssessment.model_validate(report)
    assert [item.id for item in parsed.findings] == ["F003", "F001"]


@pytest.mark.parametrize(
    ("path", "bad"),
    [
        ("schema_version", True),
        ("schema_version", 2),
        ("classification", "Maybe"),
        ("classification", "Not needed"),
        ("classification", "Potentially needed"),
        ("release_note.recommendation", "Needed"),
        ("release_note.evidence", []),
        ("release_note.reviewer", "someone"),
        ("release_note.approved_at", "today"),
        ("release_note.draft", "draft"),
        ("scope.pr_number", "8"),
        ("scope.pr_url", "https://example.org/pull/9"),
        ("scope.comparison_range", "main..dev"),
        ("scope.checkout_revision", "short"),
        ("scope.changed_file_count", 0),
        ("findings.0.id", "F000"),
        ("findings.0.classification", "Not needed"),
        ("findings.0.approval_status", "approved"),
        ("findings.0.severity", "P4"),
        ("findings.0.confidence", "sure"),
        ("findings.0.title", "  \t"),
        ("findings.0.change_type", "both"),
        ("findings.0.change_type", "new page"),
        ("findings.0.change_type", "none"),
        ("findings.0.recommended_change.existing_updates", []),
        ("findings.0.evidence.documentation", []),
        ("findings.0.evidence.documentation_missing", True),
        ("findings.0.evidence.source_of_truth", []),
        ("findings.0.evidence.source_of_truth.0.end_line", 57),
        ("findings.0.evidence.source_of_truth.0.start_line", 0),
        ("findings.0.evidence.source_of_truth.0.path", "../secret"),
        ("findings.0.evidence.documentation.0.url", "https://example.org/"),
        ("findings.0.evidence.documentation.0.description", " "),
        ("coverage.partially_inspected.0.limitation", ""),
        ("coverage.unverified.0.reason", ""),
        ("checks.skipped.0.residual_risk", " "),
        ("checks.skipped.0.reason", ""),
        ("checks.performed.0.result", ""),
        ("no_documentation_impact.0.severity", "P2"),
    ],
)
def test_invalid_assessments(report, path, bad):
    obj = report
    *parts, key = path.split(".")
    for part in parts:
        obj = obj[int(part)] if part.isdigit() else obj[part]
    obj[key] = bad
    with pytest.raises(ValidationError):
        ImpactAssessment.model_validate(report)


def test_citation_revision_and_local_evidence(report):
    ref = report["release_note"]["evidence"][0]
    report["scope"]["checkout_revision"] = "a" * 40
    ref["tree"] = "working tree"
    with pytest.raises(ValidationError, match="url"):
        ImpactAssessment.model_validate(report)
    ref.update(url=None, description="Local edits have no remote URL.")
    ImpactAssessment.model_validate(report)


@pytest.mark.parametrize("field", ["schema_version", "scope", "approved"])
def test_agent_cannot_supply_workflow_or_human_fields(report, field):
    agent = {k: v for k, v in report.items() if k not in ("schema_version", "scope")}
    agent[field] = report.get(field, True)
    with pytest.raises(ValidationError, match=field):
        ImpactConclusions.model_validate(agent)


@pytest.mark.parametrize(
    "key", ["status", "schema_version", "files", "checkout", "comparison", "diff", "pr"]
)
def test_missing_intake_fields(intake, key):
    del intake[key]
    with pytest.raises(ValidationError, match=key):
        impact.Intake.model_validate(intake)


@pytest.mark.parametrize(
    "problem",
    ["incomplete", "excluded", "dirty", "duplicate", "truncated", "sha", "patch"],
)
def test_reject_unverified_intake(intake, problem):
    if problem in ("incomplete", "excluded"):
        intake["status"] = problem
    elif problem == "dirty":
        intake["checkout"]["clean"] = False
    elif problem == "duplicate":
        intake["files"][1] = intake["files"][0]
    elif problem == "truncated":
        intake["files"].pop()
    elif problem == "sha":
        intake["checkout"]["sha"] = "a" * 40
    else:
        intake["diff"]["patch"] = ""
    with pytest.raises(ValidationError):
        impact.Intake.model_validate(intake)


@pytest.mark.parametrize(
    "field",
    [
        "pr_number",
        "pr_url",
        "target_branch",
        "merged_revision",
        "comparison_range",
        "changed_file_count",
    ],
)
def test_verified_metadata_mismatch(report, intake, field):
    scope = report["scope"]
    if field == "pr_number":
        scope.update(pr_number=9, pr_url=scope["pr_url"][:-1] + "9")
    elif field == "pr_url":
        intake["pr"]["url"] = scope["pr_url"].replace("github.com", "other.example")
    elif field == "target_branch":
        scope[field] = "main"
    elif field == "changed_file_count":
        scope[field] = 12
    elif field == "comparison_range":
        scope[field] = "a" * 40 + ".." + scope["merged_revision"]
    else:
        report = json.loads(json.dumps(report).replace(scope[field], "b" * 40))
    with pytest.raises(ValueError, match="scope." + field):
        impact.verify_scope(
            ImpactAssessment.model_validate(report),
            impact.Intake.model_validate(intake),
            None,
        )


def test_cli_records_actual_checkout_and_rechecks_it(tmp_path, report, intake, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "--allow-empty",
        "-qm",
        "simulated checkout",
    )
    (root / "untracked").write_text("local")
    source = tmp_path / "intake.json"
    source.write_text(json.dumps(intake))
    agent = tmp_path / "agent.json"
    del report["scope"], report["schema_version"]
    agent.write_text(json.dumps(report))
    args = ["--intake", str(source), "--checkout", str(root)]
    assert impact.main(["assemble", str(agent), *args]) == 0
    output = capsys.readouterr().out
    scope = json.loads(output)["scope"]
    assert scope["checkout_revision"] == git(root, "rev-parse", "HEAD").decode().strip()
    assert scope["checkout_revision"] != scope["merged_revision"]
    assert scope["local_modifications"] == ["?? untracked"]
    saved = tmp_path / "assessment.json"
    saved.write_text(output)
    assert impact.main(["validate", str(saved), *args]) == 0
    (root / "another").touch()
    assert impact.main(["validate", str(saved), *args]) == 1
    assert "scope.local_modifications" in capsys.readouterr().err
    del report["findings"][0]["evidence"]
    agent.write_text(json.dumps(report))
    assert impact.main(["assemble", str(agent), *args]) == 1
    result = capsys.readouterr()
    assert not result.out and "findings.0.evidence" in result.err
    agent.write_text('{"classification":"Needed","classification":"Not needed"}')
    assert impact.main(["assemble", str(agent), *args]) == 1
    assert "duplicate JSON field" in capsys.readouterr().err
