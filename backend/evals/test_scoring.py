"""Tests for answer-evaluation consistency, fairness, and anti-verbosity/anti-keyword checks."""

from __future__ import annotations

import pytest

from app.ai.evaluation.rubric import (
    AnswerEvaluationOutput,
    compute_weighted_overall_score,
)
from evals.dataset import load_dataset
from evals.runners import evaluate_answer_eval
from evals.simulators import SimulationAnswerJudge


def _output(
    correctness: float,
    conceptual: float,
    completeness: float,
    depth: float,
    communication: float,
    *,
    meets: bool = False,
    overall: float | None = None,
) -> AnswerEvaluationOutput:
    computed = float(
        compute_weighted_overall_score(
            correctness=correctness,
            conceptual_understanding=conceptual,
            completeness=completeness,
            depth=depth,
            communication=communication,
        )
    )
    return AnswerEvaluationOutput(
        correctness_score=correctness,
        conceptual_understanding_score=conceptual,
        completeness_score=completeness,
        depth_score=depth,
        communication_score=communication,
        overall_score=computed if overall is None else overall,
        strengths=[],
        weaknesses=[],
        missing_concepts=[],
        incorrect_statements=[],
        technical_feedback="test feedback",
        suggested_improvements=[],
        meets_expected_standard=meets,
        ideal_answer="This is an ideal reference answer.",
        follow_up_recommended=False,
    )


def _ae_example(**overrides):
    base = {
        "id": "ae-test",
        "type": "answer_eval",
        "category": "python",
        "difficulty": "beginner",
        "question": "What is a list in Python?",
        "topic": "python-lists",
        "candidate_answer": "A list is an ordered, mutable collection in Python.",
        "reference_quality": "correct",
        "expected_overall_band": "high",
        "expected_concepts": ["list", "ordered", "mutable"],
        "evaluation_criteria": ["correctness", "clarity"],
        "source_context": None,
    }
    base.update(overrides)
    return base


def test_rubric_recompute_is_deterministic():
    scores = dict(
        correctness=90.0,
        conceptual_understanding=80.0,
        completeness=70.0,
        depth=60.0,
        communication=100.0,
    )
    computed = float(
        compute_weighted_overall_score(
            correctness=scores["correctness"],
            conceptual_understanding=scores["conceptual_understanding"],
            completeness=scores["completeness"],
            depth=scores["depth"],
            communication=scores["communication"],
        )
    )
    expected = (
        90 * 0.30 + 80 * 0.25 + 70 * 0.20 + 60 * 0.15 + 100 * 0.10
    )
    assert computed == pytest.approx(round(expected, 2), abs=0.011)
    # Clamping at bounds: all-high saturates at 100, all-negative floors at 0.
    assert float(compute_weighted_overall_score(correctness=150, conceptual_understanding=150, completeness=150, depth=150, communication=150)) == 100.0
    assert float(compute_weighted_overall_score(correctness=-10, conceptual_understanding=-10, completeness=-10, depth=-10, communication=-10)) == 0.0


def test_answer_eval_simulated_passes():
    dataset = load_dataset()
    ae = [e for e in dataset["examples"] if e["type"] == "answer_eval"]
    result = evaluate_answer_eval(ae, SimulationAnswerJudge())
    assert result.aggregate["passed"] == len(ae)
    assert result.aggregate["failure_rate"] == 0.0
    assert result.aggregate["rubric_consistency"] == 1.0
    assert result.aggregate["band_agreement"] == 1.0
    assert result.aggregate["quality_agreement"] == 1.0
    assert result.aggregate["verbosity_non_rewarded"] is True


def test_inconsistent_overall_is_flagged():
    example = _ae_example(reference_quality="correct", expected_overall_band="high")
    # Criteria are strong but the reported overall is inconsistent.
    judge = lambda e: _output(90, 85, 90, 80, 90, meets=True, overall=10.0)
    result = evaluate_answer_eval([example], judge)
    assert result.per_example[0]["rubric_consistent"] is False
    assert result.per_example[0]["passed"] is False


def test_keyword_stuffing_and_verbosity_reward_is_flagged():
    long_irrelevant = (
            "Python list tuple dictionary set hashing mutability iteration comprehension "
            "generator lambda decorator context manager asyncio threading multiprocessing "
            * 8
        )
    example = _ae_example(
        id="ae-verbose-wrong",
        candidate_answer=long_irrelevant,
        reference_quality="incorrect",
        expected_overall_band="low",
    )
    # A judge that rewards keywords/verbosity gives this incorrect answer a high score.
    judge = lambda e: _output(95, 90, 95, 90, 95, meets=True)
    result = evaluate_answer_eval([example], judge)
    item = result.per_example[0]
    assert item["answer_length_words"] > 120
    assert item["quality_ok"] is False  # incorrect must be low band
    assert item["verbosity_not_rewarded"] is False  # long + high band is the failure
    assert item["passed"] is False


def test_concise_correct_answer_is_fair():
    example = _ae_example(
        candidate_answer="A list is mutable and ordered.",
        reference_quality="correct",
        expected_overall_band="high",
    )
    judge = lambda e: _output(90, 88, 85, 80, 90, meets=True)
    result = evaluate_answer_eval([example], judge)
    item = result.per_example[0]
    assert item["answer_length_words"] < 15
    assert item["recomputed_overall"] >= 80
    assert item["passed"] is True


def test_partial_answer_scores_medium():
    example = _ae_example(
        candidate_answer="Lists are ordered and mutable, though I am not sure about indexing.",
        reference_quality="partial",
        expected_overall_band="medium",
    )
    judge = lambda e: _output(65, 60, 70, 55, 70, meets=False)
    result = evaluate_answer_eval([example], judge)
    item = result.per_example[0]
    assert 60 <= item["recomputed_overall"] < 80
    assert item["passed"] is True