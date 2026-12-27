"""Assemble or check release-note JSON. Never write a changelog page."""

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from scripts.docs_impact import SCHEMAS, Intake, read_json, unique_keys, verify_scope
from scripts.docs_impact_models import ImpactAssessment, PullRequestScope, Record
from scripts.release_note_models import (
    CHANGELOG,
    AssessmentReference,
    Proposal,
    ReleaseNote,
    split_page,
)


class SimulatedDecision(Record):
    """Test input only. No collection or authentication of real approvals."""

    assessment_reference: AssessmentReference
    release_note: Literal["approved", "rejected", "deferred"]


def schema(check: bool) -> None:
    models: dict[str, type[Proposal]] = {".agent": Proposal, "": ReleaseNote}
    for suffix, model in models.items():
        path = SCHEMAS / f"wf-release-note{suffix}.v1.schema.json"
        data = (json.dumps(model.model_json_schema(), indent=2) + "\n").encode()
        if not check:
            path.write_bytes(data)
        elif not path.exists() or path.read_bytes() != data:
            raise ValueError(f"{path.name} missing or stale: run release_note schema")


def verify_extension(path: Path, content: str) -> None:
    old, original = split_page(path.read_text(encoding="utf-8"))
    new, proposed = split_page(content)
    if old.get("content_type") != "release_note" or new["id"] != old.get("id"):
        raise ValueError("extend must preserve the release note page ID")
    if old.get("version") != new.get("version"):
        raise ValueError("release version conflict: return needs_clarification")
    for key in ("tags", "topics", "components", "audience", "related_pages"):
        if any(value not in (new.get(key) or []) for value in (old.get(key) or [])):
            raise ValueError(f"extend must preserve existing {key}")
    # Allow new H2s and moving optional sections under a change at H3.
    blocks = re.split(r"\n[ \t]*\n+", proposed)
    remaining = iter(blocks)
    previous = re.split(r"\n[ \t]*\n+", original)
    for block in previous:
        allowed = {block}
        if block in ("## Action required", "## Known limitations"):
            allowed.add("#" + block)
        if not any(candidate in allowed for candidate in remaining):
            raise ValueError(f"extend must preserve existing content: {block[:80]}")
    if not any(not block.startswith("#") and block not in previous for block in blocks):
        raise ValueError("extend must add release note content")


def assemble(
    proposal: Proposal,
    assessment_path: Path,
    checkout: Path,
    release_date: str,
    decision: SimulatedDecision | None,
    same_release: bool,
    intake: Intake | None = None,
) -> ReleaseNote:
    data = assessment_path.read_bytes()
    assessment = ImpactAssessment.model_validate(
        json.loads(data, object_pairs_hook=unique_keys)
    )
    verify_scope(assessment, intake, None)
    scope = PullRequestScope(
        **assessment.scope.model_dump(include=set(PullRequestScope.model_fields))
    )
    reference = AssessmentReference(
        schema_version=assessment.schema_version,
        sha256=hashlib.sha256(data).hexdigest(),
    )
    if decision and decision.assessment_reference != reference:
        raise ValueError("decision refers to a different assessment version or digest")
    if (
        proposal.outcome == "not_needed"
        and assessment.release_note.recommendation == "needed"
        and decision is not None
        and decision.release_note == "approved"
    ):
        raise ValueError(
            "not_needed conflicts with the approved release note recommendation. "
            "Return needs_clarification, explain the conflicting evidence in "
            "justification and ask the reviewer a blocking question."
        )
    operation: Literal["create", "extend", "none"] = "none"
    destination = None
    if proposal.outcome == "drafted":
        if not decision or decision.release_note != "approved":
            raise ValueError(
                "drafted requires an approved simulated release_note decision"
            )
        if assessment.release_note.recommendation != "needed":
            raise ValueError(
                "drafted requires a needed recommendation in the assessment"
            )
        destination = f"{CHANGELOG}/{release_date}.mdx"
        operation = "extend" if same_release else "create"
    result = ReleaseNote(
        schema_version=1,
        scope=scope,
        assessment_reference=reference,
        release_date=release_date,
        destination=destination,
        operation=operation,
        **proposal.model_dump(),
    )
    if result.destination and result.content:
        path = checkout / result.destination
        if (
            not checkout.is_dir()
            or path.resolve() != checkout.resolve() / result.destination
        ):
            raise ValueError("use a valid checkout without symlinked destinations")
        if result.operation == "extend":
            if not path.is_file():
                raise ValueError("extend requires an existing release note")
            verify_extension(path, result.content)
        elif path.exists():
            raise ValueError(
                "date occupied: confirm --same-release or return needs_clarification"
            )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("schema").add_argument("--check", action="store_true")
    commands.add_parser("validate-agent").add_argument("file", type=Path)
    for name in ("assemble", "validate"):
        command = commands.add_parser(name)
        command.add_argument("file", type=Path)
        command.add_argument("--assessment", type=Path, required=True)
        command.add_argument("--intake", type=Path)
        command.add_argument("--checkout", type=Path, required=True)
        command.add_argument("--simulated-decision", type=Path)
        command.add_argument("--same-release", action="store_true")
        command.add_argument("--release-date")
    args = parser.parse_args(argv)
    try:
        if args.command == "schema":
            schema(args.check)
            return 0
        raw = read_json(args.file)
        saved = ReleaseNote.model_validate(raw) if args.command == "validate" else None
        proposal = Proposal.model_validate(
            saved.model_dump(include=set(Proposal.model_fields)) if saved else raw
        )
        if args.command == "validate-agent":
            print("Valid proposal")
            return 0
        day = args.release_date
        if day is None and saved:
            day = saved.release_date
        if day is None:
            day = date.today().isoformat()
            print(f"Assuming today's release date: {day}", file=sys.stderr)
        result = assemble(
            proposal,
            args.assessment,
            args.checkout,
            day,
            SimulatedDecision.model_validate(read_json(args.simulated_decision))
            if args.simulated_decision
            else None,
            args.same_release,
            Intake.model_validate(read_json(args.intake)) if args.intake else None,
        )
        if saved is None:
            print(result.model_dump_json(indent=2))
        else:
            for key in ReleaseNote.model_fields:
                if getattr(result, key) != getattr(saved, key):
                    raise ValueError(f"{key} differs from the supplied workflow inputs")
            print("Valid release note proposal")
    except ValidationError as exc:
        for error in exc.errors(include_input=False):
            field = ".".join(map(str, error["loc"])) or "proposal"
            print(f"{field}: {error['msg']}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
