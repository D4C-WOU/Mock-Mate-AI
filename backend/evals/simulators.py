"""Deterministic self-test doubles for the evaluation framework.

These are NOT models. They let the harness run and be tested without a live API
or a database. Reports using them set ``is_real_model_run = false``.

The doubles are intentionally honest:

- ``SimulationQuestionGenerator`` echoes the example as a well-formed question
  (a known-good simulated generator).
- ``SimulationAnswerJudge`` produces rubric scores consistent with the example's
  reference quality (correct/partial/incorrect) using the real rubric weights.
- ``SimulationRetriever`` performs real lexical retrieval over the RAG examples'
  source documents and returns the results; metrics are computed on those results.
"""

from __future__ import annotations

from typing import Iterable, Sequence

from app.ai.evaluation.rubric import (
    AnswerEvaluationOutput,
    GeneratedQuestionOutput,
    compute_weighted_overall_score,
)
from evals.metrics import lexical_overlap
from evals.runners import RetrievedItem


def _overall(
    correctness: float,
    conceptual_understanding: float,
    completeness: float,
    depth: float,
    communication: float,
) -> float:
    return float(
        compute_weighted_overall_score(
            correctness=correctness,
            conceptual_understanding=conceptual_understanding,
            completeness=completeness,
            depth=depth,
            communication=communication,
        )
    )


class SimulationQuestionGenerator:
    """Known-good simulated generator: returns a well-formed question per example."""

    def __call__(self, example: dict) -> GeneratedQuestionOutput:
        return GeneratedQuestionOutput(
            question_text=example["question"],
            topic=example["topic"],
            difficulty=example["difficulty"],  # type: ignore[arg-type]
            question_type="conceptual",
            skill_evaluated=example["topic"],
            evaluation_criteria=list(example["evaluation_criteria"]),
            expected_concepts=list(example["expected_concepts"]),
        )


class SimulationAnswerJudge:
    """Deterministic judge consistent with the example's reference quality."""

    _PROFILES = {
        "correct": (92.0, 88.0, 90.0, 85.0, 90.0, True),
        "partial": (60.0, 58.0, 65.0, 55.0, 70.0, False),
        "incorrect": (8.0, 10.0, 12.0, 8.0, 20.0, False),
    }

    def __call__(self, example: dict) -> AnswerEvaluationOutput:
        correctness, conceptual, completeness, depth, communication, meets = self._PROFILES[
            example["reference_quality"]
        ]
        overall = _overall(correctness, conceptual, completeness, depth, communication)
        return AnswerEvaluationOutput(
            correctness_score=correctness,
            conceptual_understanding_score=conceptual,
            completeness_score=completeness,
            depth_score=depth,
            communication_score=communication,
            overall_score=overall,
            strengths=["Addresses the core question."] if meets else [],
            weaknesses=[] if meets else ["Response does not fully answer the question."],
            missing_concepts=[] if meets else list(example["expected_concepts"]),
            incorrect_statements=[] if meets else ["Contains incorrect or irrelevant statements."],
            technical_feedback="Deterministic self-test evaluation.",
            suggested_improvements=[],
            meets_expected_standard=meets,
            ideal_answer=example["question"],
            follow_up_recommended=False,
        )


class SimulationRetriever:
    """Lexical retrieval over the RAG example source documents."""

    def __init__(self, examples: Sequence[dict]) -> None:
        self._docs = [
            RetrievedItem(
                id=example["id"],
                content=example["source_text"],
                owner_id=None,
                is_global=True,
            )
            for example in examples
        ]

    def retrieve(self, query: str, k: int) -> list[RetrievedItem]:
        scored: list[tuple[float, RetrievedItem]] = []
        for doc in self._docs:
            score = lexical_overlap(query, doc.content)
            scored.append((score, doc))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [doc for _, doc in scored[:k]]