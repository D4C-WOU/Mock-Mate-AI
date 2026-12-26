"""Tests for the evaluation dataset, metrics, and question-generation evaluation."""

from __future__ import annotations

import copy

import pytest

from app.ai.evaluation.rubric import GeneratedQuestionOutput
from evals.dataset import (
    examples_by_type,
    load_dataset,
    validate_dataset,
)
from evals.metrics import (
    concept_coverage,
    duplicate_rate,
    jaccard_similarity,
    lexical_overlap,
    mean_reciprocal_rank,
    precision_at_k,
    recall_at_k,
)
from evals.report import build_report, compare_runs
from evals.runners import evaluate_question_generation
from evals.simulators import SimulationQuestionGenerator


@pytest.fixture(scope="module")
def dataset():
    return load_dataset()


def test_dataset_loads_and_validates(dataset):
    errors = validate_dataset(dataset)
    assert errors == [], f"dataset should be valid, got: {errors}"
    assert dataset["dataset_version"] == "1.0.0"
    assert dataset["counts"]["total"] == len(dataset["examples"]) == 102
    assert dataset["expert_validated"] is False
    # No expert-validation claims.
    assert all(e.get("expert_validated") is False for e in dataset["examples"])


def test_dataset_has_expected_distribution(dataset):
    by_type = dataset["counts"]["by_type"]
    assert by_type["question_generation"] == 88
    assert by_type["answer_eval"] == 10
    assert by_type["rag"] == 4
    difficulties = dataset["counts"]["by_difficulty"]
    assert difficulties["beginner"] > 30
    assert difficulties["intermediate"] > 30
    assert difficulties["advanced"] > 20
    assert len(dataset["counts"]["by_category"]) == 11


def test_examples_by_type_groups(dataset):
    grouped = examples_by_type(dataset)
    assert set(grouped) == {"question_generation", "answer_eval", "rag"}
    assert sum(len(v) for v in grouped.values()) == 102


def _mutated_dataset(**overrides):
    dataset = load_dataset()
    dataset = copy.deepcopy(dataset)
    for key, value in overrides.items():
        dataset[key] = value
    return dataset


def test_dataset_rejects_pii():
    dataset = _mutated_dataset()
    dataset["examples"][0]["question"] = "Contact me at jane.doe@example.com"
    errors = validate_dataset(dataset)
    assert any("PII" in e for e in errors)


def test_dataset_rejects_duplicate_ids():
    dataset = _mutated_dataset()
    dataset["examples"][1]["id"] = dataset["examples"][0]["id"]
    errors = validate_dataset(dataset)
    assert any("duplicate id" in e for e in errors)


def test_dataset_rejects_bad_counts():
    dataset = _mutated_dataset()
    dataset["counts"]["total"] = 999
    errors = validate_dataset(dataset)
    assert any("counts.total" in e for e in errors)


def test_dataset_rejects_invalid_enum_and_missing_field():
    dataset = _mutated_dataset()
    dataset["examples"][0]["difficulty"] = "expert"
    dataset["examples"][1].pop("topic")
    errors = validate_dataset(dataset)
    assert any("invalid difficulty" in e for e in errors)
    assert any("missing field 'topic'" in e for e in errors)


def test_dataset_rejects_rag_snippet_not_in_source():
    dataset = _mutated_dataset()
    rag = next(e for e in dataset["examples"] if e["type"] == "rag")
    rag["relevant_snippet"] = "not present in the source"
    errors = validate_dataset(dataset)
    assert any("relevant_snippet must appear" in e for e in errors)


def test_metric_precision_recall_mrr():
    assert precision_at_k(["a", "b", "c"], {"a", "c"}, k=2) == 0.5
    assert precision_at_k(["a", "b"], {"a", "c"}) == 0.5
    assert recall_at_k(["a", "b"], {"a", "c", "d"}) == pytest.approx(1 / 3)
    assert recall_at_k(["a"], {"a"}, k=1) == 1.0
    # MRR: first result relevant at rank 2, second at rank 1 -> mean 0.75
    mrr = mean_reciprocal_rank([["x", "a"], ["a"]], lambda item: item == "a")
    assert mrr == pytest.approx(0.75)


def test_metric_jaccard_and_duplicates():
    assert jaccard_similarity("the quick brown fox", "the quick fox") == pytest.approx(0.75)
    assert jaccard_similarity("", "") == 1.0
    assert jaccard_similarity("abc", "") == 0.0
    assert duplicate_rate(["a b c", "a b c", "x y z"]) == pytest.approx(2 / 3)
    assert duplicate_rate([]) == 0.0


def test_metric_concept_coverage_and_lexical_overlap():
    assert concept_coverage(["python", "list"], ["python", "tuple", "list"]) == pytest.approx(2 / 3)
    assert concept_coverage([], ["a"]) == 0.0
    assert lexical_overlap("the quick brown fox", "quick brown fox") == pytest.approx(0.75)
    assert lexical_overlap("", "something") == 0.0


def _qg_example(**overrides):
    base = {
        "id": "qg-test-1",
        "type": "question_generation",
        "category": "python",
        "difficulty": "beginner",
        "question": "What is a list in Python?",
        "topic": "python-lists",
        "expected_concepts": ["list", "ordered", "mutable"],
        "evaluation_criteria": ["correctness", "clarity"],
        "expected_answer_characteristics": ["defines list", "gives example"],
        "source_context": None,
    }
    base.update(overrides)
    return base


def _echo_generator(example):
    return GeneratedQuestionOutput(
        question_text=example["question"],
        topic=example["topic"],
        difficulty=example["difficulty"],
        question_type="conceptual",
        skill_evaluated=example["topic"],
        evaluation_criteria=list(example["evaluation_criteria"]),
        expected_concepts=list(example["expected_concepts"]),
    )


def test_question_generation_simulated_passes(dataset):
    qg = [e for e in dataset["examples"] if e["type"] == "question_generation"]
    result = evaluate_question_generation(qg, SimulationQuestionGenerator())
    assert result.aggregate["failure_rate"] == 0.0
    assert result.aggregate["duplicate_rate"] == 0.0
    assert result.aggregate["difficulty_alignment"] == 1.0
    assert result.aggregate["passed"] == len(qg)


def test_question_generation_detects_duplicates():
    examples = [_qg_example(id=f"q{i}") for i in range(3)]
    examples[2]["question"] = examples[0]["question"]

    def duplicate_gen(example):
        # Echo, but force the third to duplicate the first.
        if example["id"] == "q2":
            return _echo_generator({**example, "question": examples[0]["question"]})
        return _echo_generator(example)

    result = evaluate_question_generation(examples, duplicate_gen)
    assert result.aggregate["duplicate_rate"] > 0.0
    assert result.aggregate["duplicate_pair_count"] >= 1


def test_question_generation_detects_difficulty_mismatch():
    examples = [_qg_example(id=f"q{i}", difficulty="beginner") for i in range(3)]

    def wrong_difficulty(example):
        return _echo_generator({**example, "difficulty": "advanced"})

    result = evaluate_question_generation(examples, wrong_difficulty)
    assert result.aggregate["difficulty_alignment"] == 0.0
    assert all("difficulty_mismatch" in item["failures"] for item in result.per_example)


def test_question_generation_detects_low_relevance():
    examples = [_qg_example(id=f"q{i}") for i in range(3)]

    def irrelevant(example):
        return GeneratedQuestionOutput(
            question_text="What is the capital of France?",
            topic="geography-capitals",
            difficulty=example["difficulty"],
            question_type="conceptual",
            skill_evaluated="geography",
            evaluation_criteria=list(example["evaluation_criteria"]),
            expected_concepts=["completely", "unrelated", "concepts"],
        )

    result = evaluate_question_generation(examples, irrelevant)
    assert result.aggregate["topic_relevance"] < 0.5
    assert all("low_topic_relevance" in item["failures"] for item in result.per_example)


def test_report_and_compare():
    dataset = load_dataset()
    qg = [e for e in dataset["examples"] if e["type"] == "question_generation"]
    good = evaluate_question_generation(qg, SimulationQuestionGenerator()).aggregate
    bad = evaluate_question_generation(
        qg,
        lambda e: _echo_generator({**e, "difficulty": "advanced" if e["difficulty"] != "advanced" else "beginner"}),
    ).aggregate

    report_good = build_report(
        dataset_version="1.0.0",
        dataset_size=len(dataset["examples"]),
        results={"question_generation": good},
        execution_seconds=1.0,
        mode="deterministic_self_test",
        is_real_model_run=False,
    )
    report_bad = build_report(
        dataset_version="1.0.0",
        dataset_size=len(dataset["examples"]),
        results={"question_generation": bad},
        execution_seconds=1.0,
        mode="deterministic_self_test",
        is_real_model_run=False,
    )
    assert report_good["metrics_by_check"]["question_generation"]["difficulty_alignment"] == 1.0
    assert report_bad["metrics_by_check"]["question_generation"]["difficulty_alignment"] < 1.0
    assert report_good["is_real_model_run"] is False

    comparison = compare_runs(report_good, report_bad)
    assert "question_generation.difficulty_alignment" in comparison["regressed"]
    assert "regressed" in comparison["summary"]
    assert report_bad["metrics_by_check"]["question_generation"]["difficulty_alignment"] < 1.0


def test_report_flags_non_real_runs():
    report = build_report(
        dataset_version="1.0.0",
        dataset_size=1,
        results={},
        execution_seconds=0.1,
        mode="deterministic_self_test",
        is_real_model_run=False,
    )
    assert report["is_real_model_run"] is False
    assert any("benchmark" in note for note in report["notes"])