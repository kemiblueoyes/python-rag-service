"""Render an Issue from a validated assessment, without editing its conclusions."""

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

from scripts.docs_impact_models import FileReference, Finding, ImpactAssessment
from scripts.docs_impact_summary import plain
from scripts.docs_intake import git

LIMIT = 65536


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe(value: str) -> str:
    # Break mentions, bare links and bidi overrides before Markdown rendering.
    value = " ".join(value.split())
    value = "".join(c for c in value if unicodedata.category(c) not in {"Cc", "Cf"})
    value = re.sub(r"(?i)(https?://|www\.)", r"\1" + "\u200b", value)
    return value.replace("@", "@\u200b").replace("#", "#\u200b")


def text(value: str) -> str:
    escaped = (
        plain(safe(value))
        .replace("://", "&#58;//")
        .replace("$", "&#36;")
        .replace(r"&\#x27;", "'")
    )

    return re.sub(r"^(\d*)([-=.])", r"\1\\\2", escaped)


def details(title: str, lines: list[str]) -> str:
    return (
        f"<details><summary>{title}</summary>\n\n" + "\n".join(lines) + "\n\n</details>"
    )


@dataclass(frozen=True)
class Source:
    repository: str
    title: str
    run: int | None
    attempt: int
    generated: datetime | None


@dataclass(frozen=True)
class Proposal:
    number: int
    marker: str
    title: str
    body: str
    fingerprint: str
    actionable: bool


@lru_cache(maxsize=256)
def line_count(revision: str, path: str) -> int:
    if (
        not path
        or any(x in ("", ".", "..") for x in path.split("/"))
        or "\\" in path
        or any(ord(c) < 32 for c in path)
    ):
        return 0
    root = Path.cwd()
    entry = git(root, "--literal-pathspecs", "ls-tree", "-z", revision, "--", path)
    if not entry.startswith((b"100644 blob ", b"100755 blob ")):
        return 0
    if int(git(root, "cat-file", "-s", f"{revision}:{path}")) > 16 * 1024 * 1024:
        return 0
    data = git(root, "cat-file", "blob", f"{revision}:{path}")
    return data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))


def normalize(value: Any, key: str = "") -> Any:
    """Ignore whitespace normalized by the renderer, retaining literal paths."""
    if isinstance(value, dict):
        return {k: normalize(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [normalize(v, key) for v in value]
    if isinstance(value, str) and key not in {
        "path",
        "location",
        "suggested_location",
        "target_branch",
        "url",
        "pr_url",
    }:
        return " ".join(value.split())
    return value


def change_and_gap(finding: Finding, title: str) -> tuple[str, str]:
    """Separate explicit behavior changes from the gap without rewriting claims."""
    gap = " ".join(finding.drift.split())
    sentences = re.split(r"(?<=[.!?]) +", gap)
    files = {Path(ref.path).name for ref in finding.evidence.source_of_truth}

    def concise(sentence: str) -> bool:
        return (
            len(sentence) <= 240
            and not any(name in sentence for name in files)
            and not re.search(r"\S+/\S+|https?:|\bline \d+", sentence)
        )

    documentation = re.compile(
        r"\b(docs?|guides?|reference|documentation|still|pages?|omits?|README)\b", re.I
    )
    # Some assessments describe both sides in one sentence.
    for i, sentence in enumerate(sentences):
        if not re.search(r"\b(now|no longer|instead)\b", sentence, re.I):
            continue
        behavior, contrast, _ = sentence.partition(", but ")
        if not concise(behavior) or documentation.search(behavior):
            continue
        if contrast:
            return behavior + ".", gap
        if len(sentences) == 1:
            break
        # A short follow-up can explain the effect on readers or reports.
        end = i + 1
        if (
            i > 0
            and end < len(sentences)
            and concise(sentences[end])
            and not documentation.search(sentences[end])
        ):
            end += 1
        return " ".join(sentences[i:end]), " ".join(sentences[:i] + sentences[end:])

    # Older assessments may describe only the documentation problem. Prefer
    # a self-contained behavior statement over a filename or a code excerpt.
    for ref in finding.evidence.source_of_truth:
        sentence = re.split(r"(?<=[.!?]) +", " ".join(ref.description.split()))[0]
        if (
            concise(sentence)
            and not documentation.search(sentence)
            and re.search(
                r"\b(can|allows?|supports?|defaults?|requires?|returns?|uses?|is|are)\b",
                sentence,
                re.I,
            )
        ):
            return sentence, gap
    subject = re.split(r"(?<=[.!?]) +", " ".join(title.split()))[0]
    return subject if subject.endswith((".", "!", "?")) else subject + ".", gap


def render(a: ImpactAssessment, source: Source, digest: str) -> Proposal:
    scope = a.scope
    n = scope.pr_number
    rev = scope.merged_revision
    repo = source.repository
    base = f"https://github.com/{repo}"
    if (
        not re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
        or scope.pr_url != f"{base}/pull/{n}"
        or scope.checkout_revision != rev
        or scope.local_modifications
        or not re.fullmatch("[a-f0-9]{64}", digest)
    ):
        raise ValueError("Unverified assessment scope")
    marker = f"<!-- docs-assessment:v1 {repo} PR {n} -->"
    title = f"[Documentation] PR #{n} — " + " ".join(safe(source.title).split())
    title = title.replace("<", "‹").replace(">", "›")
    if len(title) > 256:
        title = title[:255] + "…"
    # The exact digest remains visible. Display formatting and CI paths are
    # excluded from equivalence, while findings and coverage remain significant.
    canonical = a.model_dump(exclude={"scope": {"checkout_path"}})
    fingerprint = sha(
        json.dumps(normalize(canonical), sort_keys=True, separators=(",", ":")).encode()
    )

    def link(location: str, ref: FileReference | None = None) -> str:
        path = ref.path if ref else location.partition("#")[0]
        count = line_count(rev, path)
        label = text(location)
        anchor = ""
        if ref:
            label += f" · L{ref.start_line}"
            anchor = f"#L{ref.start_line}"
            if ref.end_line != ref.start_line:
                label += f"–L{ref.end_line}"
                anchor += f"-L{ref.end_line}"
        if not count or (ref and ref.end_line > count):
            return label + " (location unverified)"
        return f"[{label}]({base}/blob/{rev}/{quote(path, safe='/')}{anchor})"

    def cites(refs: list[FileReference]) -> list[str]:
        return [f"- {link(r.path, r)} — {text(r.description)}" for r in refs]

    out = [
        "## Documentation impact",
        f"**{a.classification}** · {len(a.findings)} "
        f"{'finding' if len(a.findings) == 1 else 'findings'} · "
        f"Release note **{a.release_note.recommendation}**",
        f"[PR #{n} — {text(source.title)}]({scope.pr_url}) merged into "
        f"**{text(scope.target_branch)}** at "
        f"[revision {rev[:12]}]({base}/commit/{rev}).",
        "## Findings",
    ]
    if not a.findings:
        out.append("No individual findings were reported.")
    for f in sorted(a.findings, key=lambda item: item.severity):
        e = f.evidence
        change = f.recommended_change
        behavior, gap = change_and_gap(f, source.title)
        out.extend(
            [
                f"### {f.id} — {text(f.title)}",
                "| Classification | Severity | Confidence |\n|---|---|---|\n"
                f"| {f.classification} | {f.severity} | {f.confidence.capitalize()} |",
                "**What changed**",
                text(behavior),
                "**Documentation gap**",
                text(gap),
                "**Reader impact**",
                text(f.impact),
                "**Recommended updates**",
                text(change.summary),
            ]
        )
        updates = [
            f"- {link(u.location)} — {text(u.reason)}" for u in change.existing_updates
        ]
        for page in change.new_pages:
            updates.append(
                f"- Proposed {text(page.content_type)} at "
                f"{text(page.suggested_location)} — {text(page.purpose)} "
                f"{text(page.relationship)} {text(page.rationale)}"
            )
        out.append("\n".join(updates))
        evidence = ["**Implementation**", "", *cites(e.source_of_truth)]
        if e.documentation:
            evidence.extend(
                ["", "**Affected documentation**", "", *cites(e.documentation)]
            )
        for loc in e.expected_locations:
            evidence.extend(
                [
                    "",
                    f"**Expected location** — {text(loc.location)}. "
                    f"{text(loc.reason)} Searched "
                    f"{text(', '.join(loc.surfaces_searched))}.",
                ]
            )
        evidence.extend(
            [
                "",
                "**Surfaces checked**",
                "",
                *["- " + text(x) for x in f.surfaces_checked],
            ]
        )
        out.append(details("Supporting evidence", evidence))
        if f.glossary_and_terminology:
            out.append("**Glossary and terminology**")
            for term in f.glossary_and_terminology:
                out.extend([text(term.recommendation), "\n".join(cites(term.evidence))])
        if f.unresolved_questions:
            out.extend(
                [
                    "**Open questions**",
                    "\n".join("- " + text(q) for q in f.unresolved_questions),
                ]
            )

    note = a.release_note
    out.extend(
        [
            "## Release note",
            f"**Recommendation — {note.recommendation}**",
            text(note.justification),
        ]
    )
    if note.uncertainty:
        out.append(text(note.uncertainty))
    if note.unresolved_questions:
        out.extend(
            [
                "**Open questions**",
                "\n".join("- " + text(q) for q in note.unresolved_questions),
            ]
        )
    out.append(details("Release note evidence", cites(note.evidence)))
    c = a.coverage
    out.append("## Assessment coverage and limitations")
    for heading, items in [
        ("Changes inspected", [text(x) for x in c.inspected_changes]),
        ("Fully inspected documentation", [text(x) for x in c.fully_inspected]),
        (
            "Partially inspected documentation",
            [
                text(f"{x.location} — {x.inspected} {x.limitation}")
                for x in c.partially_inspected
            ],
        ),
        (
            "Unverified areas",
            [text(f"{x.location} — {x.reason}") for x in c.unverified],
        ),
        (
            "Changes requiring no documentation",
            [
                text(f"{x.change} — {x.justification}")
                for x in a.no_documentation_impact
            ],
        ),
        (
            "Checks performed",
            [text(f"{x.check} — {x.result}") for x in a.checks.performed],
        ),
        (
            "Checks skipped",
            [
                text(f"{x.check} — {x.reason} {x.residual_risk}")
                for x in a.checks.skipped
            ],
        ),
    ]:
        out.append(
            details(
                f"{heading} ({len(items)})",
                ["- " + x for x in items] or ["None reported."],
            )
        )
    out.append("## Assessment details")
    if source.run:
        out.append(
            f"[Workflow run {source.run}, attempt {source.attempt}]"
            f"({base}/actions/runs/{source.run}/attempts/{source.attempt})"
        )
    date = (
        source.generated.date().isoformat() + " UTC"
        if source.generated
        else "unavailable"
    )
    out.append(
        f"Generated {date} · Assessment schema v{a.schema_version}\n\n"
        f"Assessment revision (SHA-256) `{digest}`"
    )
    content = "\n\n".join(out)
    checksum = sha((fingerprint + "\n" + content).encode())
    body = (
        f"{marker}\n<!-- comparison {fingerprint} content {checksum} -->\n\n{content}"
    )
    return Proposal(
        n, marker, title, body, fingerprint, a.classification != "Not needed"
    )
