"""Exercise evaluation limits and report formats without live providers."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from rag_service.commands import (
    evaluate_answers,
    evaluate_bm25,
    evaluate_hybrid,
    evaluate_hybrid_reranking,
    evaluate_reranking,
    evaluate_retrieval,
)
from rag_service.config import SettingsLoadError, load_settings, settings
from rag_service.generation.models import GeneratedAnswer
from rag_service.models.chunk import DocumentChunk
from rag_service.operations import adapters
from rag_service.retrieval import RetrievalResult
from rag_service.vectorstores.base import SearchResult


def test_depth_default_and_overrides(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EVALUATION_DEPTH", raising=False)
    assert load_settings().evaluation_depth == 5
    (tmp_path / ".env").write_text("EVALUATION_DEPTH=6")
    assert load_settings().evaluation_depth == 6
    monkeypatch.setenv("EVALUATION_DEPTH", "1")
    assert load_settings().evaluation_depth == 1


@pytest.mark.parametrize("value", ["0", "-1", "1.5", "invalid"])
def test_invalid_depth(tmp_path, monkeypatch, value):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("EVALUATION_DEPTH", value)
    with pytest.raises(
        SettingsLoadError, match="EVALUATION_DEPTH: .*integer of at least 1"
    ):
        load_settings()


@pytest.fixture
def chunks(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(settings, "voyage_api_key", "test")
    monkeypatch.setattr(settings, "openai_api_key", "test")
    monkeypatch.setattr(settings, "qdrant_url", "http://localhost:6333")
    chunks = [
        DocumentChunk(
            chunk_id=f"chunk-{i}",
            document_id="doc",
            source="wordpress",
            source_id="1",
            title="Setup",
            url="https://example.org",
            content_type="page",
            text=f"Configuration step {i}",
            sequence=i,
        )
        for i in range(6)
    ]
    dataset = {
        "dataset_id": "test",
        "version": "1",
        "cases": [
            {
                "id": "all-steps",
                "category": "multi_section",
                "query": "Configuration steps",
                "retrieval": {
                    "relevant_sources": [
                        {
                            "document_id": "doc",
                            "title": "Setup",
                            "chunk_id": chunk.chunk_id,
                        }
                        for chunk in chunks
                    ]
                },
                "answer": {"expected_sufficient_evidence": True},
            }
        ],
    }
    path = evaluate_retrieval.DATASET_PATH
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(dataset))
    return chunks


@pytest.mark.parametrize("depth", [5, 6, 8])
def test_baselines_use_same_depth(chunks, monkeypatch, depth):
    monkeypatch.setattr(settings, "evaluation_depth", depth)
    retrieval = Mock()
    retrieval.retrieve.side_effect = lambda request: [
        RetrievalResult(chunk, 1.0) for chunk in chunks[: request.limit]
    ]
    for command in (evaluate_retrieval, evaluate_answers):
        monkeypatch.setattr(command, "create_retrieval_service", lambda _: retrieval)
    generator = Mock()
    generator.generate.return_value = GeneratedAnswer(
        "Insufficient evidence", (), False
    )
    monkeypatch.setattr(
        evaluate_answers, "create_answer_generator", lambda _: generator
    )

    result = adapters.evaluate("test")
    evaluate_answers.main()

    assert [call.args[0].limit for call in retrieval.retrieve.call_args_list] == [
        depth,
        depth,
    ]
    assert result["retrieval_configuration"]["k"] == depth
    assert result["failed_case_ids"] == (["all-steps"] if depth < 6 else [])
    assert result["summary"]["mean_recall_at_k"] == min(depth, 6) / 6
    assert f"Precision@{depth}" in Path(result["report_paths"]["markdown"]).read_text()
    answer = json.loads(evaluate_answers.JSON_OUTPUT_PATH.read_text())
    assert answer["retrieval_limit"] == depth
    assert len(generator.generate.call_args.kwargs["results"]) == min(depth, 6)


@pytest.mark.parametrize("depth", [1, 5, 6, 8])
@pytest.mark.parametrize(
    "command, results_key",
    [
        (evaluate_bm25, "bm25_results"),
        (evaluate_hybrid, "hybrid_results"),
        (evaluate_reranking, "reranked_results"),
        (evaluate_hybrid_reranking, "reranked_results"),
    ],
)
def test_experiment_depth(chunks, monkeypatch, command, results_key, depth):
    monkeypatch.setattr(settings, "evaluation_depth", depth)
    if command is not evaluate_reranking:
        monkeypatch.setattr(command, "_load_chunks", lambda: chunks)
    if command is not evaluate_bm25:
        vectors = Mock()
        vectors.search.return_value = [SearchResult(chunk, 1.0) for chunk in chunks]
        monkeypatch.setattr(command, "create_vector_store", lambda _: vectors)
        monkeypatch.setattr(command, "create_embedding_provider", lambda _: Mock())
    if command in (evaluate_reranking, evaluate_hybrid_reranking):
        client = Mock()
        client.rerank.return_value = SimpleNamespace(
            total_tokens=10,
            results=[
                SimpleNamespace(index=i, relevance_score=1.0)
                for i in range(min(depth, len(chunks)))
            ],
        )
        monkeypatch.setattr("voyageai.client.Client", lambda **kwargs: client)

    command.main()

    if command in (evaluate_reranking, evaluate_hybrid_reranking):
        assert client.rerank.call_args.kwargs["top_k"] == min(depth, len(chunks))
    report = json.loads(command.JSON_OUTPUT_PATH.read_text())
    assert report["evaluation_depth"] == depth
    assert len(report["cases"][0][results_key]) == min(depth, 6)
    assert report["cases"][0]["passed"] is (depth >= 6)
    assert report["summary"][f"mean_precision_at_{depth}"] == 1
    assert report["summary"][f"primary_hit_rate_at_{depth}"] == 1
    assert report["summary"][f"mean_recall_at_{depth}"] == min(depth, 6) / 6
    markdown = command.MARKDOWN_OUTPUT_PATH.read_text()
    assert f"Mean recall@{depth}" in markdown
    assert f"Precision@{depth}" in markdown
    if depth != 5:
        assert "@5" not in markdown
        assert "_at_5" not in json.dumps(report)
