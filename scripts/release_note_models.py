"""Strict transfer contracts for release-note proposals, independent of file writes."""

import re
from datetime import date
from typing import Annotated, Any, Literal, Self

import yaml
from pydantic import Field, model_validator

from scripts.docs_impact_models import (
    FileReference,
    Positive,
    PullRequestScope,
    Record,
    Text,
    Version,
)

CHANGELOG = "fern/docs/pages/changelog"
PLACEHOLDER = "/docs/replace-with-verified-path"
SEE = {
    f"See [Page or section title]({PLACEHOLDER}).",
    f"See [Upgrade or migration guide]({PLACEHOLDER}).",
}
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Day = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class Frontmatter(Record):
    id: Text
    title: Text
    subtitle: Text
    description: Text
    content_type: Literal["release_note"]
    lifecycle_status: Literal["review"]
    topics: list[Text] = Field(min_length=1)
    components: list[Text] | None = Field(default=None, min_length=1)
    tags: list[Text] = Field(min_length=1)
    audience: list[Text] = Field(min_length=1)
    last_modified: date
    version: Text | None = None
    related_pages: list[Text] | None = Field(default=None, min_length=1)


def split_page(content: str) -> tuple[dict[str, Any], str]:
    match = re.fullmatch(r"---\n(.+?)\n---\n(.*)", content.replace("\r\n", "\n"), re.S)
    if not match or not match[2].strip():
        raise ValueError("content needs YAML frontmatter and a non-empty MDX body")
    try:
        node = yaml.compose(match[1], Loader=yaml.SafeLoader)
        if not isinstance(node, yaml.MappingNode):
            raise ValueError("frontmatter must be a mapping")
        keys = [k.value for k, _ in node.value if isinstance(k, yaml.ScalarNode)]
        if len(keys) != len(node.value) or len(keys) != len(set(keys)) or "<<" in keys:
            raise ValueError("use unique frontmatter keys without YAML merges")
        metadata = yaml.safe_load(match[1])
    except (yaml.YAMLError, OverflowError, TypeError) as exc:
        raise ValueError(f"invalid YAML frontmatter: {exc}") from exc
    return metadata, match[2].strip()


class Placeholder(Record):
    line: Positive
    intended_destination: Text


class Proposal(Record):
    outcome: Literal["drafted", "not_needed", "needs_clarification"]
    justification: Text
    content: Text | None
    evidence: list[FileReference]
    related_documentation: list[FileReference]
    unresolved_placeholders: list[Placeholder]
    unresolved_questions: list[Text]
    limitations: list[Text]

    @model_validator(mode="after")
    def check_proposal(self) -> Self:
        if bool(self.unresolved_questions) != (self.outcome == "needs_clarification"):
            raise ValueError(
                "blocking questions require needs_clarification and vice versa"
            )
        if self.outcome != "drafted":
            if self.content is not None or self.unresolved_placeholders:
                raise ValueError(
                    "only drafted proposals can have content or placeholders"
                )
            return self
        if not self.content or not self.evidence:
            raise ValueError("drafted requires MDX content and implementation evidence")
        meta, body = split_page(self.content)
        if isinstance(meta.get("last_modified"), str):
            meta["last_modified"] = date.fromisoformat(meta["last_modified"])
        Frontmatter.model_validate(meta)
        if re.search(
            r"<[^>\n]+>|replace-with-verified-path|Page or section title", str(meta)
        ):
            raise ValueError("remove placeholders from frontmatter")
        lines = []
        for number, line in enumerate(self.content.splitlines(), 1):
            if PLACEHOLDER in line or "[Page or section title]" in line:
                if line.strip() not in SEE or line.strip() not in body.splitlines():
                    raise ValueError(
                        f"use an exact template See placeholder at line {number}"
                    )
                lines.append(number)
        if sorted(item.line for item in self.unresolved_placeholders) != lines:
            raise ValueError(
                f"list each unresolved placeholder once at MDX lines {lines}"
            )
        return self


class AssessmentReference(Record):
    schema_version: Version
    sha256: Digest


class ReleaseNote(Proposal):
    schema_version: Version
    scope: PullRequestScope
    assessment_reference: AssessmentReference
    release_date: Day
    destination: Text | None
    operation: Literal["create", "extend", "none"]

    @model_validator(mode="after")
    def check_destination(self) -> Self:
        date.fromisoformat(self.release_date)
        if self.outcome == "drafted":
            if self.operation == "none":
                raise ValueError("drafted requires create or extend")
            expected = f"{CHANGELOG}/{self.release_date}.mdx"
            if self.destination != expected:
                raise ValueError(f"destination must be {expected}")
        elif self.operation != "none" or self.destination is not None:
            raise ValueError("non-drafts require operation none and null destination")
        repo = self.scope.pr_url.rsplit("/pull/", 1)[0]
        for ref in self.evidence + self.related_documentation:
            if ref.tree != "merged revision" or (
                ref.url
                and not ref.url.startswith(f"{repo}/blob/{self.scope.merged_revision}/")
            ):
                raise ValueError(f"cite {ref.path} at the originating merged revision")
        return self
