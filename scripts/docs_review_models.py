"""Strict, recoverable per-item review records. No simulated approval inputs."""

import re
from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from scripts.docs_impact_models import (
    AssessmentReference,
    Digest,
    Positive,
    Record,
    Text,
    Version,
)

Decision = Literal["approved", "rejected", "deferred"]


class Cycle(Record):
    assessment_reference: AssessmentReference
    fingerprint: Digest
    revision: Positive
    cycle_id: Digest
    items: dict[str, Text]
    recommendation: Literal["needed", "uncertain", "not needed"]

    @property
    def version(self) -> str:
        return f"{self.assessment_reference.sha256[:12]}-r{self.revision}"


class Vote(Record):
    item: Text
    decision: Decision
    reason: Text | None
    revision: Positive
    comment_id: Positive
    comment_sha256: Digest
    reviewer_id: Positive
    reviewer: Text
    decided_at: Text
    invalidated: Literal["edited", "deleted", "unauthorized"] | None = None


class Approval(Record):
    schema_version: Version = 1
    repository: Text
    issue_number: Positive
    pr_number: Positive
    cycles: list[Cycle] = Field(min_length=1)
    history: list[Vote] = Field(default_factory=list)
    through: int = Field(ge=0)
    suspended: bool = False
    feedback: dict[str, Text] = Field(default_factory=dict)
    decisions: dict[str, Vote | None]

    @property
    def current(self) -> Cycle:
        return self.cycles[-1]

    def latest(self) -> dict[str, Vote | None]:
        result: dict[str, Vote | None] = dict.fromkeys(self.current.items)
        if not self.suspended:
            for vote in self.history:
                if vote.revision == self.current.revision:
                    # Never fall back to a superseded approval.
                    result[vote.item] = None if vote.invalidated else vote
        return result

    @model_validator(mode="after")
    def consistent(self) -> Self:
        cycles = {c.revision: c for c in self.cycles}
        if (
            list(cycles) != sorted(cycles)
            or len(cycles) != len(self.cycles)
            or len({c.cycle_id for c in self.cycles}) != len(self.cycles)
        ):
            raise ValueError("Invalid cycle sequence")
        for cycle in self.cycles:
            if "release-note" not in cycle.items or any(
                not re.fullmatch(r"F(?:00[1-9]|0[1-9]\d|[1-9]\d{2,})|release-note", k)
                for k in cycle.items
            ):
                raise ValueError("Invalid review items")
        seen = set()
        last = 0
        for v in self.history:
            c = cycles.get(v.revision)
            if (
                not c
                or v.item not in c.items
                or not last <= v.comment_id <= self.through
                or (v.comment_id, v.item) in seen
                or not datetime.fromisoformat(v.decided_at).tzinfo
            ):
                raise ValueError("Invalid decision history")
            if (
                v.item == "release-note"
                and v.decision == "approved"
                and c.recommendation != "needed"
            ):
                raise ValueError("No confirmed release note recommendation")
            last = v.comment_id
            seen.add((v.comment_id, v.item))
        if self.decisions != self.latest():
            raise ValueError("Decisions disagree with history")
        return self
