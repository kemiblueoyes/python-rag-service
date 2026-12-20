"""Build a reviewable evaluation dataset from candidate cases and local chunks."""

import argparse
import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from rag_service.evaluation.models import EvaluationDataset
from rag_service.models.chunk import DocumentChunk

DEFAULT_CHUNKS = Path("data/wordpress-chunks.json")
DEFAULT_OUTPUT = Path("data/evaluation/dataset-draft.json")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build_dataset(
    candidates: dict[str, Any], chunks: list[DocumentChunk]
) -> EvaluationDataset:
    """Resolve candidate source references using trusted chunk metadata."""
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    if not chunks or len(by_id) != len(chunks):
        raise ValueError("The chunk file must contain chunks with unique IDs.")
    raw_cases = candidates.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("Provide at least one candidate case.")
    resolved_cases = []
    for case in raw_cases:
        if not isinstance(case, dict) or not isinstance(case.get("retrieval"), dict):
            raise ValueError("Each case must contain a retrieval object.")
        case_id = case.get("id", "(missing ID)")
        retrieval = dict(case["retrieval"])
        for field in ("relevant_sources", "nonrelevant_sources"):
            refs = retrieval.get(field, [])
            if not isinstance(refs, list):
                raise ValueError(f"{case_id}: {field} must be a list.")
            resolved = []
            for ref in refs:
                allowed = (
                    {"chunk_id", "role"}
                    if field == "relevant_sources"
                    else {"chunk_id"}
                )
                if not isinstance(ref, dict) or not set(ref) <= allowed:
                    raise ValueError(
                        f"{case_id}: use chunk_id and, for relevant sources, "
                        "optional role."
                    )
                chunk_id = ref.get("chunk_id")
                if not isinstance(chunk_id, str) or chunk_id not in by_id:
                    raise ValueError(
                        f"{case_id}: unknown or missing chunk ID in {field}."
                    )
                chunk = by_id[chunk_id]
                source = {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "title": chunk.title,
                    "heading_path": chunk.heading_path,
                }
                if "role" in ref:
                    source["role"] = ref["role"]
                resolved.append(source)
            retrieval[field] = resolved
        resolved_cases.append({**case, "retrieval": retrieval})
    dataset = EvaluationDataset.model_validate({**candidates, "cases": resolved_cases})
    # This tool prepares datasets for both retrieval and answer evaluation.
    for item in dataset.cases:
        if not item.id.strip() or not item.query.strip():
            raise ValueError("Case IDs and queries must not be blank.")
        if item.answer is None:
            raise ValueError(f"{item.id}: provide an answer expectation.")
        if item.answer.expected_sufficient_evidence and (
            not item.answer.required_points
            or any(not point.strip() for point in item.answer.required_points)
        ):
            raise ValueError(
                f"{item.id}: answerable cases need nonblank required points."
            )
        if item.retrieval.expect_empty and item.answer.expected_sufficient_evidence:
            raise ValueError(
                f"{item.id}: an empty retrieval result cannot support an answer."
            )
        if not item.answer.expected_sufficient_evidence and item.answer.required_points:
            raise ValueError(
                f"{item.id}: insufficient-evidence cases must not define "
                "required answer points."
            )
    if not dataset.dataset_id.strip() or not dataset.version.strip():
        raise ValueError("Dataset ID and version must not be blank.")
    return dataset


def create_dataset(
    candidates_path: Path, chunks_path: Path, output_path: Path
) -> EvaluationDataset:
    """Read local inputs and write a new dataset without replacing an existing file."""
    if output_path.resolve() == Path("evaluation/datasets/baseline.json").resolve():
        raise ValueError(
            "Write a draft first. Review it before installing it as baseline.json."
        )
    candidates = _read_json(candidates_path)
    raw_chunks = _read_json(chunks_path)
    if not isinstance(candidates, dict) or not isinstance(raw_chunks, list):
        raise ValueError("Expected a candidate dataset object and a chunk array.")
    chunks = [DocumentChunk.model_validate(chunk) for chunk in raw_chunks]
    dataset = build_dataset(candidates, chunks)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8") as file:
        file.write(dataset.model_dump_json(indent=2, exclude_none=True) + "\n")
    return dataset


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--candidates", type=Path, required=True, help="Candidate cases JSON file."
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=DEFAULT_CHUNKS,
        help="Retrieval-ready chunk JSON file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="New draft dataset path.",
    )
    args = parser.parse_args()
    try:
        dataset = create_dataset(args.candidates, args.chunks, args.output)
    except ValidationError as exc:
        # Report field locations without echoing potentially private input content.
        fields = "; ".join(
            ".".join(str(part) for part in error["loc"]) or "dataset"
            for error in exc.errors()
        )
        parser.exit(1, f"ERROR: Invalid dataset or chunk data at: {fields}\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")
    print(
        f"Wrote {len(dataset.cases)} draft cases to {args.output}. "
        "Review before using as baseline.json."
    )


if __name__ == "__main__":
    main()
