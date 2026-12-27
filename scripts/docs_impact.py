"""Generate, assemble and validate wf-docs-impact JSON from the repository root."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from scripts.docs_impact_models import (
    ImpactAssessment,
    ImpactConclusions,
    Positive,
    PullRequestScope,
    Revision,
    Scope,
    Text,
    Version,
)
from scripts.docs_intake import git

SCHEMAS = Path(__file__).resolve().parents[1] / "doc-infrastructure/agentic-workflow"


def schema_files() -> dict[str, str]:
    models: dict[str, type[BaseModel]] = {
        "wf-docs-impact.agent.v1.schema.json": ImpactConclusions,
        "wf-docs-impact.v1.schema.json": ImpactAssessment,
    }
    return {
        name: json.dumps(model.model_json_schema(), indent=2) + "\n"
        for name, model in models.items()
    }


def generate(check: bool) -> None:
    for name, contents in schema_files().items():
        path = SCHEMAS / name
        if not check:
            path.write_text(contents, encoding="utf-8")
        elif not path.exists() or path.read_bytes() != contents.encode():
            raise ValueError(f"{name} is missing or stale. Run the schema command.")


# Consume the relevant fields of the verified v1 artifact. The intake collector
# owns GitHub reconciliation and patch replay. Do not run it during assessment.
class IntakeFields(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore")


class IntakePR(IntakeFields):
    url: Text
    target: Text
    merge_sha: Revision
    changed_files: Positive


class IntakeCheckout(IntakeFields):
    sha: Revision
    clean: bool


class IntakeDiff(IntakeFields):
    encoding: Literal["utf-8", "base64"]
    patch: Text


class IntakeFile(IntakeFields):
    filename: Text


class Intake(IntakeFields):
    schema_version: Version
    status: Literal["complete"]
    number: Positive
    repository: Text
    pr: IntakePR
    comparison: Text
    checkout: IntakeCheckout
    files: list[IntakeFile]
    diff: IntakeDiff

    @model_validator(mode="after")
    def check_verified_fields(self) -> Self:
        if not self.checkout.clean or self.checkout.sha != self.pr.merge_sha:
            raise ValueError("intake.checkout must be clean at pr.merge_sha")
        if not self.pr.url.endswith(f"/{self.repository}/pull/{self.number}"):
            raise ValueError("intake.pr.url conflicts with repository or number")
        if (
            len(self.files) != self.pr.changed_files
            or len({f.filename for f in self.files}) != self.pr.changed_files
        ):
            raise ValueError(
                "intake.files must contain pr.changed_files distinct files"
            )
        return self

    def scope(self) -> PullRequestScope:
        return PullRequestScope(
            pr_number=self.number,
            pr_url=self.pr.url,
            target_branch=self.pr.target,
            merged_revision=self.pr.merge_sha,
            comparison_range=self.comparison,
            changed_file_count=self.pr.changed_files,
        )


def checkout_fields(path: Path) -> dict[str, Any]:
    root = Path(git(path, "rev-parse", "--show-toplevel").decode().rstrip("\n"))
    status = git(
        root, "--no-optional-locks", "status", "--porcelain=v1", "--untracked-files=all"
    )
    return {
        "checkout_path": str(root),
        "checkout_revision": git(root, "rev-parse", "HEAD").decode().strip(),
        "local_modifications": status.decode().splitlines(),
    }


def assemble(
    conclusions: ImpactConclusions, intake: Intake, checkout: Path
) -> ImpactAssessment:
    scope = Scope(**intake.scope().model_dump(), **checkout_fields(checkout))
    return ImpactAssessment(schema_version=1, scope=scope, **conclusions.model_dump())


def verify_scope(
    assessment: ImpactAssessment, intake: Intake | None, checkout: Path | None
) -> None:
    expected = intake.scope().model_dump() if intake else {}
    if checkout is not None:
        expected.update(checkout_fields(checkout))
    for key, value in expected.items():
        if getattr(assessment.scope, key) != value:
            raise ValueError(
                f"scope.{key} differs from the supplied intake or checkout"
            )


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    schema = commands.add_parser("schema", help="Regenerate both JSON schemas")
    schema.add_argument("--check", action="store_true", help="Only check for drift")
    build = commands.add_parser(
        "assemble", help="Write a complete assessment to stdout"
    )
    build.add_argument("conclusions", type=Path)
    build.add_argument("--intake", type=Path, required=True)
    build.add_argument("--checkout", type=Path, required=True)
    validate = commands.add_parser("validate", help="Check an existing assessment")
    validate.add_argument("assessment", type=Path)
    validate.add_argument("--intake", type=Path)
    validate.add_argument("--checkout", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "schema":
            generate(args.check)
            return 0
        intake = Intake.model_validate(read_json(args.intake)) if args.intake else None
        if args.command == "assemble":
            assert intake is not None
            conclusions = ImpactConclusions.model_validate(read_json(args.conclusions))
            print(
                assemble(conclusions, intake, args.checkout).model_dump_json(indent=2)
            )
        else:
            assessment = ImpactAssessment.model_validate(read_json(args.assessment))
            verify_scope(assessment, intake, args.checkout)
            print("Valid assessment")
    except ValidationError as exc:
        for error in exc.errors(include_input=False):
            path = ".".join(map(str, error["loc"])) or "assessment"
            print(f"{path}: {error['msg']}", file=sys.stderr)
        return 1
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
