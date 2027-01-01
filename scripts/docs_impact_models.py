"""Version 1 documentation impact contracts. These are internal workflow models."""

import re
from typing import Annotated, Literal, Self
from urllib.parse import unquote, urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Text = Annotated[str, Field(pattern=r"\S")]
Positive = Annotated[int, Field(ge=1)]
Revision = Annotated[str, Field(pattern=r"^[a-f0-9]{40}$")]
Version = Annotated[int, Field(ge=1, le=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class AssessmentReference(Record):
    schema_version: Version
    sha256: Digest


class FileReference(Record):
    """Cite one passage. Explain unavailable links in the description."""

    path: Text
    start_line: Positive
    end_line: Positive
    tree: Literal["merged revision", "working tree"]
    url: Text | None
    description: Text

    @model_validator(mode="after")
    def check_location(self) -> Self:
        if self.path.startswith("/") or ".." in self.path.split("/"):
            raise ValueError("path must be relative to the repository")
        if self.end_line < self.start_line:
            raise ValueError("end_line must be at least start_line")
        if self.url is not None:
            link = urlsplit(self.url)
            anchor = f"L{self.start_line}"
            if self.end_line != self.start_line:
                anchor += f"-L{self.end_line}"
            if (
                link.scheme != "https"
                or not link.hostname
                or not re.fullmatch(
                    r"/[^/]+/[^/]+/blob/[0-9a-f]{40}/" + re.escape(self.path),
                    unquote(link.path),
                )
                or link.fragment != anchor
            ):
                raise ValueError("url must link to the commit, path and cited lines")
        return self


References = Annotated[list[FileReference], Field(min_length=1)]


class ExpectedLocation(Record):
    location: Text
    reason: Text
    surfaces_searched: list[Text] = Field(min_length=1)


class Evidence(Record):
    source_of_truth: References
    documentation: list[FileReference]
    documentation_missing: bool
    expected_locations: list[ExpectedLocation]

    @model_validator(mode="after")
    def check_documentation(self) -> Self:
        if self.documentation_missing and not self.expected_locations:
            raise ValueError("expected_locations must identify missing documentation")
        if not self.documentation_missing and not self.documentation:
            raise ValueError("documentation must cite at least one affected passage")
        return self


class Update(Record):
    location: Text
    reason: Text


class NewPage(Record):
    purpose: Text
    content_type: Text
    suggested_location: Text
    relationship: Text
    rationale: Text


class Recommendation(Record):
    summary: Text
    existing_updates: list[Update]
    new_pages: list[NewPage]


class TerminologyChange(Record):
    recommendation: Text
    evidence: References


class Finding(Record):
    id: str = Field(pattern=r"^F(00[1-9]|0[1-9][0-9]|[1-9][0-9]{2,})$")
    title: Text
    severity: Literal["P0", "P1", "P2", "P3"]
    confidence: Literal["confirmed", "likely", "unverified"]
    classification: Literal["Needed", "Potentially needed"]
    change_type: Literal["update existing", "new page", "both"]
    drift: Text
    impact: Text
    evidence: Evidence
    surfaces_checked: list[Text] = Field(min_length=1)
    recommended_change: Recommendation
    glossary_and_terminology: list[TerminologyChange]
    unresolved_questions: list[Text]

    @model_validator(mode="after")
    def check_change_type(self) -> Self:
        change = self.recommended_change
        if bool(change.existing_updates) != (self.change_type != "new page"):
            raise ValueError(
                "recommended_change.existing_updates conflicts with change_type"
            )
        if bool(change.new_pages) != (self.change_type != "update existing"):
            raise ValueError("recommended_change.new_pages conflicts with change_type")
        return self


class ReleaseNote(Record):
    """An independent recommendation, without draft text or review decisions."""

    recommendation: Literal["needed", "not needed", "uncertain"]
    justification: Text
    evidence: References
    uncertainty: Text | None
    unresolved_questions: list[Text]

    @model_validator(mode="after")
    def check_uncertainty(self) -> Self:
        if self.recommendation == "uncertain" and not self.uncertainty:
            raise ValueError(
                "uncertainty must explain why the recommendation is uncertain"
            )
        return self


class NoImpact(Record):
    change: Text
    justification: Text


class PartialInspection(Record):
    location: Text
    inspected: Text
    limitation: Text


class Unverified(Record):
    location: Text
    reason: Text


class Coverage(Record):
    inspected_changes: list[Text] = Field(min_length=1)
    fully_inspected: list[Text]
    partially_inspected: list[PartialInspection]
    unverified: list[Unverified]


class PerformedCheck(Record):
    check: Text
    result: Text


class SkippedCheck(Record):
    check: Text
    reason: Text
    residual_risk: Text


class Checks(Record):
    performed: list[PerformedCheck]
    skipped: list[SkippedCheck]


class ImpactConclusions(Record):
    """The agent supplies only this part of an automated assessment."""

    classification: Literal["Needed", "Potentially needed", "Not needed"]
    release_note: ReleaseNote
    findings: list[Finding]
    no_documentation_impact: list[NoImpact]
    coverage: Coverage
    checks: Checks

    @field_validator("findings")
    @classmethod
    def unique_ids(cls, findings: list[Finding]) -> list[Finding]:
        seen = set()
        for finding in findings:
            if finding.id in seen:
                raise ValueError(f"duplicate finding id {finding.id}")
            seen.add(finding.id)
        return findings

    @model_validator(mode="after")
    def check_classification(self) -> Self:
        has_needed_finding = any(f.classification == "Needed" for f in self.findings)
        if self.classification == "Not needed":
            if self.findings or self.release_note.recommendation != "not needed":
                raise ValueError(
                    "classification 'Not needed' requires empty findings and "
                    "release_note.recommendation 'not needed'"
                )
            if not self.no_documentation_impact:
                raise ValueError(
                    "no_documentation_impact must explain a 'Not needed' result"
                )
        elif self.classification == "Needed":
            if not has_needed_finding and self.release_note.recommendation != "needed":
                raise ValueError(
                    "classification 'Needed' requires a 'Needed' finding or "
                    "release_note.recommendation 'needed'"
                )
        elif has_needed_finding:
            raise ValueError("classification must be 'Needed' for a 'Needed' finding")
        return self


class PullRequestScope(Record):
    pr_number: Positive
    pr_url: Text
    target_branch: Text
    merged_revision: Revision
    comparison_range: str = Field(pattern=r"^[a-f0-9]{40}\.\.[a-f0-9]{40}$")
    changed_file_count: Positive

    @model_validator(mode="after")
    def check_boundary(self) -> Self:
        if not re.fullmatch(
            rf"https://[^/\s]+/[^/\s]+/[^/\s]+/pull/{self.pr_number}", self.pr_url
        ):
            raise ValueError("pr_url must identify pr_number")
        base, end = self.comparison_range.split("..")
        if end != self.merged_revision or base == end:
            raise ValueError(
                "comparison_range must end at merged_revision and span a change"
            )
        return self


class Scope(PullRequestScope):
    checkout_path: Text
    checkout_revision: Revision
    local_modifications: list[Text]


class ImpactAssessment(ImpactConclusions):
    """The complete assessment after attaching trusted scope and version."""

    schema_version: Version
    scope: Scope

    @model_validator(mode="after")
    def check_revisions(self) -> Self:
        repo = self.scope.pr_url.rsplit("/pull/", 1)[0]
        references = list(self.release_note.evidence)
        for finding in self.findings:
            references.extend(finding.evidence.source_of_truth)
            references.extend(finding.evidence.documentation)
            for term in finding.glossary_and_terminology:
                references.extend(term.evidence)
        for ref in references:
            if ref.url is None:
                continue
            sha = (
                self.scope.merged_revision
                if ref.tree == "merged revision"
                else self.scope.checkout_revision
            )
            if not ref.url.startswith(f"{repo}/blob/{sha}/"):
                raise ValueError(
                    f"evidence url for {ref.path} must cite {repo} at {sha}"
                )
        return self
