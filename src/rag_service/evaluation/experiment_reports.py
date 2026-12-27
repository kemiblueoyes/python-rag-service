"""Shared JSON and Markdown summaries for retrieval experiments."""

from collections.abc import Sequence

from rag_service.evaluation.retrieval import (
    RetrievalEvaluationResult,
    summarize_retrieval_evaluations,
)


def _format_percentage(value: float | None) -> str:
    return "N/A" if value is None else f"{value * 100:.1f}%"


def build_answerable_summary(
    evaluations: Sequence[RetrievalEvaluationResult],
    passed_count: int,
    *,
    k: int,
) -> tuple[dict[str, float | None], list[str]]:
    """Keep experiment metric keys and labels tied to the same scoring depth."""
    metrics = summarize_retrieval_evaluations(evaluations)
    count = metrics.answerable_cases
    if not count:
        raise ValueError("At least one answerable evaluation is required.")
    success_rate = passed_count / count
    summary = {
        "answerable_cases": count,
        "successful_answerable_cases": passed_count,
        "answerable_success_rate": success_rate,
        f"primary_hit_rate_at_{k}": metrics.hit_rate_at_k,
        f"mean_precision_at_{k}": metrics.mean_precision_at_k,
        "precision_evaluable_cases": metrics.precision_evaluable_cases,
        f"mean_recall_at_{k}": metrics.mean_recall_at_k,
        "mean_reciprocal_rank": metrics.mean_reciprocal_rank,
    }
    markdown = [
        "## Answerable-case summary",
        "",
        f"- Answerable cases: **{count}**",
        f"- Successful answerable cases: **{passed_count}**",
        f"- Answerable success rate: **{_format_percentage(success_rate)}**",
        f"- Primary hit rate@{k}: **{_format_percentage(metrics.hit_rate_at_k)}**",
        f"- Mean precision@{k}: **{_format_percentage(metrics.mean_precision_at_k)}**",
        "- Precision-evaluable answerable cases: "
        f"**{metrics.precision_evaluable_cases}/{count}**",
        f"- Mean recall@{k}: **{_format_percentage(metrics.mean_recall_at_k)}**",
        f"- Mean reciprocal rank: **{metrics.mean_reciprocal_rank:.3f}**",
    ]
    return summary, markdown
