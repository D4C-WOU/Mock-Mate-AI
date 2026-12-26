from __future__ import annotations

from app.ai.evaluation.rubric import (
    AnswerEvaluationOutput,
    compute_weighted_overall_score,
)
from app.ai.llm.base import LLMProvider, LLMResult
from app.ai.prompts.evaluator import EVALUATOR_SYSTEM_PROMPT, build_evaluation_prompt


async def evaluate_answer_with_llm(
    provider: LLMProvider,
    *,
    question_text: str,
    topic: str,
    difficulty: str,
    evaluation_criteria: list[str],
    expected_concepts: list[str],
    answer_text: str,
    retrieved_context: str | None = None,
) -> LLMResult[AnswerEvaluationOutput]:
    """Evaluate a candidate answer using the 5-criterion structured rubric."""
    user_prompt = build_evaluation_prompt(
        question_text=question_text,
        topic=topic,
        difficulty=difficulty,
        evaluation_criteria=evaluation_criteria,
        expected_concepts=expected_concepts,
        answer_text=answer_text,
        retrieved_context=retrieved_context,
    )
    result = await provider.generate_structured(
        AnswerEvaluationOutput,
        system_prompt=EVALUATOR_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        operation="evaluate_answer",
        temperature=0.0,
    )
    # Recompute overall_score deterministically from the 5 rubric criteria for consistency.
    weighted_overall = compute_weighted_overall_score(
        correctness=result.data.correctness_score,
        conceptual_understanding=result.data.conceptual_understanding_score,
        completeness=result.data.completeness_score,
        depth=result.data.depth_score,
        communication=result.data.communication_score,
    )
    normalized = result.data.model_copy(update={"overall_score": float(weighted_overall)})
    return LLMResult(
        data=normalized,
        provider=result.provider,
        model=result.model,
        latency_ms=result.latency_ms,
        usage=result.usage,
        estimated_cost=result.estimated_cost,
    )
