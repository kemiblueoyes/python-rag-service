from pathlib import Path

from rag_service.evaluation.models import EvaluationDataset


class EvaluationDatasetNotFoundError(FileNotFoundError):
    """A missing dataset with a controlled diagnostic, separate from OS errors."""

    def __init__(self, dataset_path: Path) -> None:
        self.dataset_path = dataset_path
        super().__init__(self.diagnostic_message)

    @property
    def diagnostic_message(self) -> str:
        """Format only the dataset path and fixed setup guidance."""
        message = f"Evaluation dataset not found: {self.dataset_path}"
        if (
            self.dataset_path.resolve()
            == Path("evaluation/datasets/baseline.json").resolve()
        ):
            message += (
                "\n\nUse evaluation/datasets/example.baseline.json "
                "as a starting point. "
                "Save your dataset as evaluation/datasets/baseline.json and update "
                "the test cases to match your indexed content."
            )
        return message


def load_evaluation_dataset(
    path: str | Path,
) -> EvaluationDataset:
    """Load and validate an evaluation dataset from JSON."""

    dataset_path = Path(path)
    try:
        contents = dataset_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise EvaluationDatasetNotFoundError(dataset_path) from exc

    return EvaluationDataset.model_validate_json(contents)
