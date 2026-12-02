"""Missing datasets fail cleanly at CLI boundaries and propagate to operations."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from rag_service.commands import evaluate_retrieval
from rag_service.operations import adapters


@pytest.mark.parametrize(
    "command",
    [
        "evaluate_answers",
        "evaluate_bm25",
        "evaluate_hybrid",
        "evaluate_hybrid_reranking",
        "evaluate_reranking",
        "evaluate_retrieval",
    ],
)
def test_missing_dataset_cli(command: str, tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[2] / "src"
    result = subprocess.run(
        [sys.executable, "-m", f"rag_service.commands.{command}"],
        cwd=tmp_path,
        env={
            **os.environ,
            "PYTHONPATH": str(source),
            "VOYAGE_API_KEY": "test-key",
            "OPENAI_API_KEY": "test-key",
            "QDRANT_API_KEY": "test-key",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert result.stderr == (
        "Evaluation dataset not found: evaluation/datasets/baseline.json\n\n"
        "Use evaluation/datasets/example.baseline.json as a starting point. "
        "Save your dataset as evaluation/datasets/baseline.json and update "
        "the test cases to match your indexed content.\n"
    )
    assert "PASS" not in result.stdout
    assert not (tmp_path / "data").exists()


def test_operations_missing_dataset_propagates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(evaluate_retrieval.settings, "voyage_api_key", "test-key")
    monkeypatch.setattr(evaluate_retrieval.settings, "qdrant_api_key", "test-key")
    with pytest.raises(FileNotFoundError, match="Evaluation dataset not found"):
        adapters.evaluate("missing-dataset")
    assert not (tmp_path / "data").exists()
