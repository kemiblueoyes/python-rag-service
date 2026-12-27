"""Simulated PR #8 proposals and decisions. No provider calls or real approvals."""

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts import release_note as cli
from scripts.docs_impact import Intake, read_json
from scripts.release_note_models import CHANGELOG, Proposal, ReleaseNote

FIX = Path(__file__).parents[1] / "fixtures"
ASSESSMENT = FIX / "docs-impact-pr-8.simulated.json"
AGENT = FIX / "release-note-pr-8.agent.simulated.json"
DECISION = FIX / "release-note-pr-8.decision.simulated.json"
COMPLETE = FIX / "release-note-pr-8.simulated.json"
DAY = "2026-12-27"


@pytest.fixture
def proposal():
    return read_json(AGENT)


@pytest.fixture
def decision():
    return cli.SimulatedDecision.model_validate(read_json(DECISION))


def build(proposal, tmp_path, decision, same=False, assessment=ASSESSMENT):
    return cli.assemble(
        Proposal.model_validate(proposal), assessment, tmp_path, DAY, decision, same
    )


def test_simulated_examples_cli(tmp_path, capsys):
    assert cli.main(["validate-agent", str(AGENT)]) == 0
    capsys.readouterr()
    options = [
        "--checkout",
        str(tmp_path),
        "--assessment",
        str(ASSESSMENT),
        "--simulated-decision",
        str(DECISION),
    ]
    assert cli.main(["assemble", str(AGENT), *options, "--release-date", DAY]) == 0
    assert json.loads(capsys.readouterr().out) == read_json(COMPLETE)
    assert cli.main(["validate", str(COMPLETE), *options]) == 0
    capsys.readouterr()
    assert cli.main(["assemble", str(AGENT), *options]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out)["release_date"] == date.today().isoformat()
    assert "Assuming" in captured.err
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "description",
    [
        "You can now export evaluation results. Share the report with reviewers.",
        "Search now considers exact keyword matches.",
        "Search no longer returns duplicate results when both methods find a match.",
        "Documentation contributors can now check page metadata before review.",
    ],
)
def test_editorial_examples_are_transferred_as_mdx(
    proposal, tmp_path, decision, description
):
    # These examples exercise transfer only. They do not establish product claims.
    proposal["content"] = proposal["content"].split("You can now")[0] + description
    proposal["related_documentation"] = []
    result = build(proposal, tmp_path, decision)
    assert result.content == proposal["content"]
    assert result.operation == "create"


def test_approved_note_cannot_be_dismissed(proposal, tmp_path, capsys):
    proposal.update(
        outcome="not_needed", content=None, justification="Only internal code changed."
    )
    agent = tmp_path / "agent.json"
    agent.write_text(json.dumps(proposal))
    # A structurally valid saved result must also be checked against the decision.
    saved = tmp_path / "saved.json"
    saved.write_text(build(proposal, tmp_path, None).model_dump_json())
    options = [
        "--assessment",
        str(ASSESSMENT),
        "--simulated-decision",
        str(DECISION),
        "--checkout",
        str(tmp_path),
        "--release-date",
        DAY,
    ]
    for command, path in [("assemble", agent), ("validate", saved)]:
        assert cli.main([command, str(path), *options]) == 1
        captured = capsys.readouterr()
        assert not captured.out
        assert "approved" in captured.err and "needs_clarification" in captured.err


def test_approved_note_can_return_for_review(proposal, tmp_path, decision):
    proposal.update(
        outcome="needs_clarification",
        content=None,
        justification="The implementation appears to affect only internal tooling.",
        unresolved_questions=["Does the reviewer still want a public note?"],
    )
    result = build(proposal, tmp_path, decision)
    assert result.operation == "none" and result.destination is None
    assert result.justification == proposal["justification"]
    for change in [{"justification": " "}, {"unresolved_questions": []}]:
        with pytest.raises(ValidationError):
            build({**proposal, **change}, tmp_path, decision)


@pytest.mark.parametrize("state", ["deferred", "rejected"])
def test_not_needed_without_approval(proposal, tmp_path, decision, state):
    decision.release_note = state
    proposal.update(outcome="not_needed", content=None, justification="Internal only.")
    assert build(proposal, tmp_path, decision).operation == "none"


@pytest.mark.parametrize("outcome", ["not_needed", "needs_clarification"])
def test_no_write(proposal, tmp_path, outcome):
    proposal.update(
        outcome=outcome,
        content=None,
        evidence=[],
        related_documentation=[],
        justification="Internal maintenance."
        if outcome == "not_needed"
        else "Another release already uses this date.",
        unresolved_questions=[]
        if outcome == "not_needed"
        else ["Which date should identify this release?"],
    )
    result = build(proposal, tmp_path, None)
    assert result.destination is None and result.operation == "none"
    with pytest.raises(ValidationError):
        ReleaseNote.model_validate({**result.model_dump(), "operation": "create"})
    if outcome == "needs_clarification":
        with pytest.raises(ValidationError):
            Proposal.model_validate({**proposal, "unresolved_questions": []})


@pytest.mark.parametrize(
    "change",
    [
        {"outcome": "wrong"},
        {"outcome": "not_needed"},
        {"outcome": "needs_clarification", "unresolved_questions": ["Which date?"]},
        {"justification": " "},
        {"content": None},
        {"evidence": []},
        {"evidence": [{}]},
        {"unresolved_questions": ["Blocked?"]},
        {"approved": True},
        {"scope": {}},
        {"operation": "create"},
        {"limitations": [""]},
        {"unresolved_placeholders": [{"line": 1, "intended_destination": "missing"}]},
    ],
)
def test_invalid_agent_fields(proposal, change):
    with pytest.raises(ValidationError):
        Proposal.model_validate({**proposal, **change})


@pytest.mark.parametrize(
    "old,new",
    [
        ("review", "published"),
        ("review", "draft"),
        ("release_note", "how_to"),
        ("tags: [evaluation]", "tags: []"),
        ("id: RNEvaluationDepth", "id: <invented>"),
        ("topics:", "lifecycle_status: published\ntopics:"),
        ("subtitle:", "other:"),
        ("audience: [secondary]", "related_pages: [<todo>]"),
        ("last_modified: 2026-12-27", "last_modified: yesterday"),
    ],
)
def test_invalid_frontmatter(proposal, old, new):
    with pytest.raises(ValidationError):
        Proposal.model_validate(
            {**proposal, "content": proposal["content"].replace(old, new)}
        )


def test_placeholders_by_occurrence(proposal):
    line = "See [Page or section title](/docs/replace-with-verified-path)."
    proposal["content"] = (
        proposal["content"].split("See [")[0] + line + "\n\n## More\n\n" + line
    )
    with pytest.raises(ValidationError, match="placeholder"):
        Proposal.model_validate(proposal)
    proposal["unresolved_placeholders"] = [
        dict(line=n, intended_destination="Planned setup page")
        for n, s in enumerate(proposal["content"].splitlines(), 1)
        if s == line
    ]
    assert len(Proposal.model_validate(proposal).unresolved_placeholders) == 2
    proposal["content"] = proposal["content"].replace(
        "Page or section title", "Made up"
    )
    with pytest.raises(ValidationError, match="placeholder"):
        Proposal.model_validate(proposal)


def test_extension_and_conflict(tmp_path, proposal, decision):
    path = tmp_path / CHANGELOG / f"{DAY}.mdx"
    with pytest.raises(ValueError, match="existing"):
        build(proposal, tmp_path, decision, True)
    path.parent.mkdir(parents=True)
    old = proposal["content"].replace("review", "published")
    path.write_text(old)
    with pytest.raises(ValueError, match="clarification"):
        build(proposal, tmp_path, decision)
    with pytest.raises(ValueError, match="add release"):
        build(proposal, tmp_path, decision, True)
    proposal["content"] += "\n## New change\n\nAdditional change.\n"
    assert build(proposal, tmp_path, decision, True).operation == "extend"
    for before, after in [
        ("RNEvaluationDepth", "Changed"),
        ("You can now", "Removed"),
        ("tags: [evaluation]", "tags: [other]"),
        ("---\nid:", "---\nversion: v2\nid:"),
    ]:
        with pytest.raises(ValueError, match="preserve|conflict"):
            build(
                {**proposal, "content": proposal["content"].replace(before, after)},
                tmp_path,
                decision,
                True,
            )
    assert path.read_text() == old


@pytest.mark.parametrize("state", [None, "rejected", "deferred"])
def test_no_approval(proposal, tmp_path, decision, state):
    if state:
        decision.release_note = state
    with pytest.raises(ValueError, match="approved"):
        build(proposal, tmp_path, decision if state else None)


def test_release_only_and_changed_assessment(tmp_path, proposal, decision):
    import hashlib

    assessment = read_json(ASSESSMENT)
    assessment["findings"] = []
    path = tmp_path / "simulated.json"
    path.write_text(json.dumps(assessment))
    with pytest.raises(ValueError, match="digest"):
        build(proposal, tmp_path, decision, assessment=path)
    decision.assessment_reference.sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    assert build(proposal, tmp_path, decision, assessment=path).operation == "create"


@pytest.mark.parametrize(
    "field,value",
    [
        ("destination", "../2026-12-27.mdx"),
        ("destination", None),
        ("release_date", "2026-12-28"),
        ("release_date", "2026-02-30"),
        ("operation", "none"),
        ("operation", "delete"),
        ("approval", "approved"),
    ],
)
def test_invalid_complete(field, value):
    with pytest.raises(ValidationError):
        ReleaseNote.model_validate({**read_json(COMPLETE), field: value})


def test_bad_reference(proposal, tmp_path, decision):
    ref = proposal["evidence"][0]
    ref["url"] = ref["url"].replace(
        read_json(COMPLETE)["scope"]["merged_revision"], "a" * 40
    )
    with pytest.raises(ValueError, match="merged revision"):
        build(proposal, tmp_path, decision)
    ref["start_line"] = 100
    with pytest.raises(ValidationError):
        Proposal.model_validate(proposal)


def test_mismatch(tmp_path, proposal, decision):
    raw = read_json(COMPLETE)
    raw["scope"].update(pr_number=9, pr_url=raw["scope"]["pr_url"][:-1] + "9")
    path = tmp_path / "changed.json"
    path.write_text(json.dumps(raw))
    assert (
        cli.main(
            [
                "validate",
                str(path),
                "--assessment",
                str(ASSESSMENT),
                "--simulated-decision",
                str(DECISION),
                "--checkout",
                str(tmp_path),
            ]
        )
        == 1
    )
    scope = raw["scope"]
    sha = scope["merged_revision"]
    intake = Intake.model_validate(
        dict(
            schema_version=1,
            status="complete",
            number=9,
            repository="kemiblueoyes/python-rag-service",
            pr=dict(url=scope["pr_url"], target="dev", merge_sha=sha, changed_files=1),
            comparison=scope["comparison_range"],
            checkout=dict(sha=sha, clean=True),
            files=[dict(filename="example")],
            diff=dict(encoding="utf-8", patch="simulated"),
        )
    )
    with pytest.raises(ValueError, match="pr_number"):
        cli.assemble(
            Proposal.model_validate(proposal),
            ASSESSMENT,
            tmp_path,
            DAY,
            decision,
            False,
            intake,
        )


def test_schema_consistency(tmp_path, monkeypatch):
    assert cli.main(["schema", "--check"]) == 0
    for model in (Proposal, ReleaseNote):
        schema = model.model_json_schema()
        for obj in [schema, *schema["$defs"].values()]:
            assert obj["additionalProperties"] is False
            assert set(obj["properties"]) == set(obj["required"])
    monkeypatch.setattr(cli, "SCHEMAS", tmp_path)
    assert cli.main(["schema"]) == 0
    paths = list(tmp_path.glob("*.json"))
    assert len(paths) == 2
    for path in paths:
        data = path.read_bytes()
        path.write_text("{}")
        assert cli.main(["schema", "--check"]) == 1
        assert path.read_text() == "{}"
        path.write_bytes(data)


def test_extension_cannot_interrupt_a_paragraph(tmp_path, proposal, decision):
    path = tmp_path / CHANGELOG / f"{DAY}.mdx"
    path.parent.mkdir(parents=True)
    original = proposal["content"].replace("You can now", "First line.\nYou can now")
    path.write_text(original)
    proposal["content"] = original.replace("You can now", "Interruption.\nYou can now")
    with pytest.raises(ValueError, match="preserve existing content"):
        build(proposal, tmp_path, decision, same=True)


def test_invalid_recommendation_fails_even_with_simulated_approval(
    tmp_path, proposal, decision
):
    import hashlib

    report = read_json(ASSESSMENT)
    report["release_note"]["recommendation"] = "not needed"
    path = tmp_path / "simulated.json"
    path.write_text(json.dumps(report))
    decision.assessment_reference.sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="needed recommendation"):
        build(proposal, tmp_path, decision, assessment=path)
    proposal.update(outcome="not_needed", content=None, justification="Internal only.")
    result = build(proposal, tmp_path, decision, assessment=path)
    assert result.outcome == "not_needed" and result.operation == "none"


def test_missing_decision_and_bad_json_cli(tmp_path, capsys):
    options = ["--checkout", str(tmp_path), "--assessment", str(ASSESSMENT)]
    assert cli.main(["assemble", str(AGENT), *options]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "approved" in captured.err
    path = tmp_path / "simulated.json"
    path.write_text('{"outcome":"drafted","outcome":"not_needed"}')
    assert cli.main(["validate-agent", str(path)]) == 1
    assert "duplicate JSON field" in capsys.readouterr().err
