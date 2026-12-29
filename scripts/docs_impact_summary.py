"""Render validated assessment sections without interpreting agent Markdown."""

import re
from html import escape
from typing import Any

from scripts.docs_impact_models import ImpactAssessment


def plain(value: object) -> str:
    text = " ".join(str(value).split())
    return re.sub(r"([\\*_\[\]#~|!@(){}>+\x60])", r"\\\1", escape(text))


def assessment_markdown(a: ImpactAssessment) -> str:
    lines = [
        f"## Documentation impact — {a.classification}",
        f"**Release note** — {a.release_note.recommendation}",
        "",
        plain(a.release_note.justification),
    ]
    if a.release_note.uncertainty:
        lines.append(plain(a.release_note.uncertainty))
    questions = list(a.release_note.unresolved_questions)
    if a.classification == "Not needed":
        lines.extend(["", "No further documentation work is required."])
    for f in a.findings:
        lines.extend(
            [
                "",
                f"### {f.id} · {f.severity} · {f.confidence} — {plain(f.title)}",
                "",
                plain(f.drift),
                "",
                plain(f.impact),
                "",
                plain(f.recommended_change.summary),
            ]
        )
        paths = dict.fromkeys(ref.path for ref in f.evidence.documentation)
        for path in paths:
            lines.append(f"- Affected documentation — {plain(path)}")
        for location in f.evidence.expected_locations:
            lines.append(
                f"- Missing from {plain(location.location)} — {plain(location.reason)}"
            )
        for update in f.recommended_change.existing_updates:
            lines.append(f"- Update {plain(update.location)} — {plain(update.reason)}")
        for page in f.recommended_change.new_pages:
            lines.append(
                f"- Add {plain(page.suggested_location)} — {plain(page.purpose)}"
            )
        for term in f.glossary_and_terminology:
            lines.append(f"- Terminology — {plain(term.recommendation)}")
        questions.extend(f.unresolved_questions)
    if a.no_documentation_impact:
        lines.extend(["", "### Changes that need no documentation"])
        for item in a.no_documentation_impact:
            lines.append(f"- {plain(item.change)} — {plain(item.justification)}")
    lines.extend(["", "### Open questions"])
    lines.extend([f"- {plain(q)}" for q in questions] or ["None reported."])
    lines.extend(["", "### Coverage and limitations"])
    for change in a.coverage.inspected_changes:
        lines.append(f"- Inspected change — {plain(change)}")
    for path in a.coverage.fully_inspected:
        lines.append(f"- Fully inspected — {plain(path)}")
    for part in a.coverage.partially_inspected:
        lines.append(
            f"- Partially inspected {plain(part.location)} — "
            f"{plain(part.inspected)}. {plain(part.limitation)}"
        )
    for gap in a.coverage.unverified:
        lines.append(f"- Unverified {plain(gap.location)} — {plain(gap.reason)}")
    for check in a.checks.skipped:
        lines.append(
            f"- Skipped {plain(check.check)} — {plain(check.reason)}. "
            f"{plain(check.residual_risk)}"
        )
    return "\n".join(lines)


def render(report: dict[str, Any], result: ImpactAssessment | None) -> str:
    cost = report["estimated_usd"]
    tokens = report["usage"]
    usage = "unavailable"
    if tokens:
        usage = (
            f"{tokens['input_tokens']} input ({tokens['cached_input_tokens']} cached), "
            f"{tokens['output_tokens']} output"
        )
        if "cache_write_input_tokens" in tokens:
            writes = tokens["cache_write_input_tokens"]
            usage += f", {writes} input tokens written to cache"
    seconds = report["duration_seconds"]
    lines = [
        f"## wf-docs-impact · PR #{plain(report['pr'])}",
        f"Merge — {plain(report.get('merged_revision', 'unverified'))}",
        "",
        f"Run ID {plain(report['run_id'])} · "
        f"Run {plain(report['run_number'])}, attempt {plain(report['attempt'])} · "
        f"Dry run {report['dry_run']} · Model {plain(report['model'])} · "
        f"Effort {plain(report['effort'])}",
        "",
        "Dry runs still incur API charges when Codex runs.",
        "",
        f"Duration — {str(seconds) + ' s' if seconds is not None else 'unavailable'}. "
        f"Workflow retries — {report['workflow_retries']}.",
        "",
        f"CLI token totals — {usage}",
        "",
        f"Estimated cost — {f'USD {cost:.6f}' if cost is not None else 'unavailable'}. "
        "Monitor actual charges separately against the $10 monthly target.",
    ]
    if warning := report.get("usage_warning"):
        lines.extend(["", plain(warning)])
    if result is not None:
        lines.extend(
            [
                "",
                "Both schemas, Pydantic models, checkout, intake scope and "
                "conclusion preservation passed.",
                "",
                assessment_markdown(result),
            ]
        )
    elif report["status"] == "disabled":
        lines.extend(["", "Assessment disabled. No documentation decision was made."])
    else:
        lines.extend(
            [
                "",
                "**Assessment unsuccessful. No decision was made.**",
                "",
                plain(report["error"]),
            ]
        )
    text = "\n".join(lines)
    if len(text.encode()) > 950000:
        return (
            text.encode()[:940000].decode(errors="ignore")
            + "\n\nSummary truncated. See the artifact."
        )
    return text
