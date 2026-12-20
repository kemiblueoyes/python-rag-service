import json
from pathlib import Path
from typing import Any

import pytest

from rag_service.commands.create_evaluation_dataset import build_dataset, create_dataset
from rag_service.models.chunk import DocumentChunk


@pytest.fixture
def chunk() -> DocumentChunk:
    return DocumentChunk(
        chunk_id="c1", document_id="d1", source="wordpress", source_id="1",
        title="API keys", url="https://example.com/keys", content_type="page",
        text="API keys expire after 90 days.", heading_path=["Expiration"], sequence=0,
    )


@pytest.fixture
def candidates() -> dict[str, Any]:
    return {
        "dataset_id": "test", "version": "1.0", "cases": [{
            "id": "case-1", "category": "exact_answer", "query": "When do keys expire?",
            "retrieval": {"relevant_sources": [{"chunk_id": "c1", "role": "primary"}]},
            "answer": {
                "expected_sufficient_evidence": True,
                "required_points": ["90 days"],
            },
        }],
    }


def test_resolves_metadata(candidates: dict[str, Any], chunk: DocumentChunk) -> None:
    result = build_dataset(candidates, [chunk])
    source = result.cases[0].retrieval.relevant_sources[0]
    assert (source.chunk_id, source.document_id, source.title, source.heading_path) == (
        "c1", "d1", "API keys", ["Expiration"],
    )


def test_unknown_id(candidates: dict[str, Any], chunk: DocumentChunk) -> None:
    candidates["cases"][0]["retrieval"]["relevant_sources"][0]["chunk_id"] = "unknown"
    with pytest.raises(ValueError, match="unknown or missing chunk ID"):
        build_dataset(candidates, [chunk])


def test_rejects_supplied_metadata(
    candidates: dict[str, Any], chunk: DocumentChunk
) -> None:
    candidates["cases"][0]["retrieval"]["relevant_sources"][0]["title"] = "Wrong"
    with pytest.raises(ValueError, match="use chunk_id"):
        build_dataset(candidates, [chunk])


def test_empty_dataset(candidates: dict[str, Any], chunk: DocumentChunk) -> None:
    candidates["cases"] = []
    with pytest.raises(ValueError, match="at least one"):
        build_dataset(candidates, [chunk])


def test_expected_empty(candidates: dict[str, Any], chunk: DocumentChunk) -> None:
    case = candidates["cases"][0]
    case["category"] = "unanswerable"
    case["retrieval"] = {"expect_empty": True}
    case["answer"] = {"expected_sufficient_evidence": False}
    assert build_dataset(candidates, [chunk]).cases[0].retrieval.expect_empty


def test_no_overwrite(
    tmp_path: Path, candidates: dict[str, Any], chunk: DocumentChunk
) -> None:
    candidate_path = tmp_path / "candidates.json"
    chunk_path = tmp_path / "chunks.json"
    output_path = tmp_path / "draft.json"
    candidate_path.write_text(json.dumps(candidates), encoding="utf-8")
    chunk_path.write_text(json.dumps([chunk.model_dump(mode="json")]), encoding="utf-8")
    create_dataset(candidate_path, chunk_path, output_path)
    initial = output_path.read_bytes()
    with pytest.raises(FileExistsError):
        create_dataset(candidate_path, chunk_path, output_path)
    assert output_path.read_bytes() == initial
