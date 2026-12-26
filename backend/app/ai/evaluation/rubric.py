from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, Field

QuestionType = Literal[
    "conceptual",
    "practical",
    "scenario_based",
    "problem_solving",
    "follow_up",
]

DifficultyLevel = Literal["beginner", "intermediate", "advanced"]


class GeneratedQuestionOutput(BaseModel):
    """Structured question output produced by the LLM interviewer."""

    question_text: str = Field(min_length=10, max_length=2000)
    topic: str = Field(min_length=2, max_length=120)
    difficulty: DifficultyLevel
    question_type: QuestionType
    skill_evaluated: str = Field(min_length=1, max_length=120)
    evaluation_criteria: list[str] = Field(min_length=1, max_length=8)
    expected_concepts: list[str] = Field(min_length=1, max_length=10)


class AnswerEvaluationOutput(BaseModel):
    """Structured 5-criterion rubric evaluation produced by the LLM evaluator."""

    correctness_score: float = Field(ge=0, le=100)
    conceptual_understanding_score: float = Field(ge=0, le=100)
    completeness_score: float = Field(ge=0, le=100)
    depth_score: float = Field(ge=0, le=100)
    communication_score: float = Field(ge=0, le=100)
    overall_score: float = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list, max_length=8)
    weaknesses: list[str] = Field(default_factory=list, max_length=8)
    missing_concepts: list[str] = Field(default_factory=list, max_length=10)
    incorrect_statements: list[str] = Field(default_factory=list, max_length=8)
    technical_feedback: str = Field(min_length=10, max_length=2000)
    suggested_improvements: list[str] = Field(default_factory=list, max_length=8)
    meets_expected_standard: bool
    ideal_answer: str = Field(min_length=10, max_length=3000)
    follow_up_recommended: bool = False


class FinalReportNarrativeOutput(BaseModel):
    """Optional structured narrative summary synthesized for the final report."""

    performance_summary: str = Field(min_length=10, max_length=1500)
    readiness_assessment: str = Field(min_length=10, max_length=1000)
    recommended_topics: list[str] = Field(default_factory=list, max_length=10)


def compute_weighted_overall_score(
    *,
    correctness: float,
    conceptual_understanding: float,
    completeness: float,
    depth: float,
    communication: float,
) -> Decimal:
    """Compute a consistent rubric overall score (0.00–100.00) from the 5 criteria.

    Weights emphasize technical correctness and conceptual understanding while
    accounting for completeness, depth, and communication clarity.
    """
    weighted = (
        correctness * 0.30
        + conceptual_understanding * 0.25
        + completeness * 0.20
        + depth * 0.15
        + communication * 0.10
    )
    clamped = max(0.0, min(100.0, weighted))
    return Decimal(str(clamped)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def to_score_decimal(value: float) -> Decimal:
    clamped = max(0.0, min(100.0, value))
    return Decimal(str(clamped)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
