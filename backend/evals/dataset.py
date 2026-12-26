"""Golden evaluation dataset loading and validation."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

VALID_CATEGORIES = {
    "python",
    "javascript",
    "sql",
    "data_structures_algorithms",
    "backend",
    "rest_apis",
    "database_concepts",
    "machine_learning",
    "generative_ai",
    "rag",
    "llm_fundamentals",
}
VALID_DIFFICULTIES = {"beginner", "intermediate", "advanced"}
VALID_TYPES = {"question_generation", "answer_eval", "rag"}

REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "question_generation": (
        "id",
        "type",
        "category",
        "difficulty",
        "question",
        "topic",
        "expected_concepts",
        "evaluation_criteria",
        "expected_answer_characteristics",
    ),
    "answer_eval": (
        "id",
        "type",
        "category",
        "difficulty",
        "question",
        "topic",
        "candidate_answer",
        "reference_quality",
        "expected_overall_band",
        "expected_concepts",
        "evaluation_criteria",
    ),
    "rag": (
        "id",
        "type",
        "category",
        "difficulty",
        "query",
        "source_title",
        "source_text",
        "relevant_snippet",
        "expected_concepts",
        "evaluation_criteria",
    ),
}

# Simple PII indicators: emails and phone-like digit sequences. The dataset must
# contain no candidate personal information.
_PII_PATTERN = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b|\b\d{3}[-.]?\d{3}[-.]?\d{4}\b")


def default_dataset_path() -> Path:
    return Path(__file__).resolve().parent / "datasets" / "golden_dataset.json"


def load_dataset(path: str | Path | None = None) -> dict[str, Any]:
    """Load the golden dataset from disk."""
    dataset_path = Path(path) if path else default_dataset_path()
    with dataset_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _example_errors(example: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    example_id = str(example.get("id") or "<no-id>")
    example_type = example.get("type")
    if example_type not in VALID_TYPES:
        return [f"{example_id}: unknown type {example_type!r}"]

    for field in REQUIRED_FIELDS[example_type]:
        if field not in example:
            errors.append(f"{example_id}: missing field {field!r}")

    if example.get("category") not in VALID_CATEGORIES:
        errors.append(f"{example_id}: invalid category {example.get('category')!r}")
    if example.get("difficulty") not in VALID_DIFFICULTIES:
        errors.append(f"{example_id}: invalid difficulty {example.get('difficulty')!r}")

    if example_type == "answer_eval":
        if example.get("reference_quality") not in {"correct", "partial", "incorrect"}:
            errors.append(f"{example_id}: invalid reference_quality")
        if example.get("expected_overall_band") not in {"high", "medium", "low"}:
            errors.append(f"{example_id}: invalid expected_overall_band")
    elif example_type == "rag":
        if not example.get("source_text") or not example.get("relevant_snippet"):
            errors.append(f"{example_id}: rag example needs source_text and relevant_snippet")
        if example.get("relevant_snippet") not in (example.get("source_text") or ""):
            errors.append(f"{example_id}: relevant_snippet must appear in source_text")

    # Non-empty text fields.
    text_fields = {
        "question_generation": ("question", "topic"),
        "answer_eval": ("question", "topic", "candidate_answer"),
        "rag": ("query", "source_title", "source_text", "relevant_snippet"),
    }[example_type]
    for field in text_fields:
        value = example.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{example_id}: field {field!r} must be non-empty text")

    for list_field in ("expected_concepts", "evaluation_criteria"):
        value = example.get(list_field)
        if not isinstance(value, list) or not value:
            errors.append(f"{example_id}: {list_field} must be a non-empty list")

    # PII scan across all string values.
    for key, value in example.items():
        if isinstance(value, str) and _PII_PATTERN.search(value):
            errors.append(f"{example_id}: possible PII in {key!r}")

    return errors


def validate_dataset(dataset: dict[str, Any]) -> list[str]:
    """Return a list of validation errors (empty when the dataset is valid)."""
    errors: list[str] = []
    examples = dataset.get("examples")
    if not isinstance(examples, list) or not examples:
        return ["dataset: 'examples' must be a non-empty list"]

    seen_ids: set[str] = set()
    for index, example in enumerate(examples):
        if not isinstance(example, dict):
            errors.append(f"examples[{index}]: not an object")
            continue
        example_id = str(example.get("id") or f"<index-{index}>")
        if example_id in seen_ids:
            errors.append(f"{example_id}: duplicate id")
        seen_ids.add(example_id)
        errors.extend(_example_errors(example))

    # Counts must match the declared summary when present.
    declared_counts = dataset.get("counts")
    if isinstance(declared_counts, dict):
        actual_total = len(examples)
        if declared_counts.get("total") != actual_total:
            errors.append(
                f"counts.total mismatch: declared {declared_counts.get('total')} actual {actual_total}"
            )
        actual_by_type = Counter(e.get("type") for e in examples if isinstance(e, dict))
        declared_by_type = declared_counts.get("by_type") or {}
        for example_type, count in actual_by_type.items():
            if declared_by_type.get(example_type) != count:
                errors.append(
                    f"counts.by_type.{example_type} mismatch: "
                    f"declared {declared_by_type.get(example_type)} actual {count}"
                )

    if dataset.get("expert_validated") is not False:
        errors.append("dataset.expert_validated must be false (examples are not expert-validated)")

    return errors


def examples_by_type(dataset: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for example in dataset.get("examples", []):
        grouped.setdefault(example["type"], []).append(example)
    return grouped