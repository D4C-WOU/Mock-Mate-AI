"""MockMate evaluation framework (deterministic-first, optional live)."""

from evals.dataset import default_dataset_path, examples_by_type, load_dataset, validate_dataset
from evals.report import build_report, compare_runs
from evals.runners import (
    RetrievedItem,
    evaluate_answer_eval,
    evaluate_question_generation,
    evaluate_rag,
    evaluate_rag_isolation,
)

__all__ = [
    "default_dataset_path",
    "examples_by_type",
    "load_dataset",
    "validate_dataset",
    "build_report",
    "compare_runs",
    "evaluate_question_generation",
    "evaluate_answer_eval",
    "evaluate_rag",
    "evaluate_rag_isolation",
    "RetrievedItem",
]