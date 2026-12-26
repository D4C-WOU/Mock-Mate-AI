from __future__ import annotations

from collections import deque
from decimal import Decimal
from typing import Any

import pytest

from app.ai.evaluation.rubric import AnswerEvaluationOutput, GeneratedQuestionOutput
from app.ai.guardrails.interview_guard import (
    decide_adaptive_next_step,
    is_duplicate_question,
    select_relevant_topics,
)
from app.ai.llm.base import LLMInvalidOutputError, LLMResult, LLMUsage
from app.ai.workflows.interview_workflow import build_interview_workflow


class ScriptedLLMProvider:
    """Deterministic fake provider returning pre-scripted structured outputs."""

    provider_name = "mock"
    model_name = "mock-model-v1"

    def __init__(self, responses: list[Any]) -> None:
        self._responses = deque(responses)
        self.operations: list[str] = []

    async def generate_structured(
        self,
        schema: type[Any],
        *,
        system_prompt: str,
        user_prompt: str,
        operation: str,
        temperature: float = 0.2,
    ) -> LLMResult[Any]:
        del system_prompt, user_prompt, temperature
        self.operations.append(operation)
        item = self._responses.popleft()
        assert isinstance(item, schema), f"Expected {schema}, got {type(item)}"
        return LLMResult(
            data=item,
            provider=self.provider_name,
            model=self.model_name,
            latency_ms=42,
            usage=LLMUsage(input_tokens=100, output_tokens=50),
            estimated_cost=Decimal("0.000100"),
        )


def _make_question(text: str, topic: str = "PostgreSQL", difficulty: str = "intermediate") -> GeneratedQuestionOutput:
    return GeneratedQuestionOutput(
        question_text=text,
        topic=topic,
        difficulty=difficulty,  # type: ignore[arg-type]
        question_type="conceptual",
        skill_evaluated=topic,
        evaluation_criteria=["Technical accuracy"],
        expected_concepts=["B-tree", "Index scan"],
    )


def _make_eval(score: float, *, follow_up: bool = False) -> AnswerEvaluationOutput:
    return AnswerEvaluationOutput(
        correctness_score=score,
        conceptual_understanding_score=score,
        completeness_score=score,
        depth_score=score,
        communication_score=score,
        overall_score=score,
        strengths=["Clear explanation"] if score >= 60 else [],
        weaknesses=["Missing edge cases"] if score < 80 else [],
        missing_concepts=["Write amplification"] if score < 80 else [],
        incorrect_statements=[],
        technical_feedback="Solid rubric feedback based on submitted answer.",
        suggested_improvements=["Discuss trade-offs"],
        meets_expected_standard=score >= 70,
        ideal_answer="A balanced technical answer covering trade-offs.",
        follow_up_recommended=follow_up,
    )


def test_topic_selection_and_duplicate_detection() -> None:
    topics = select_relevant_topics(
        category="Backend Development",
        target_skills=["Python", "FastAPI", "PostgreSQL"],
        missing_skills=["PostgreSQL"],
        resume_text="Python FastAPI developer",
        job_text="Need PostgreSQL and FastAPI",
    )
    assert topics[0] == "PostgreSQL"
    assert "Python" in topics

    assert is_duplicate_question(
        "Explain how a B-tree index works in PostgreSQL?",
        ["Explain how a B-tree index works in PostgreSQL."],
    )
    assert not is_duplicate_question(
        "How does MVCC handle concurrent transactions in PostgreSQL?",
        ["Explain how a B-tree index works in PostgreSQL."],
    )


def test_adaptive_policy_rules() -> None:
    # Strong answer -> increase difficulty.
    strong = decide_adaptive_next_step(
        latest_score=88.0,
        previous_scores=[88.0],
        current_difficulty="beginner",
        questions_completed=1,
        max_questions=5,
        follow_ups_on_current_topic=0,
        max_follow_ups_per_topic=2,
        follow_up_recommended=False,
    )
    assert strong.action == "advance_topic"
    assert strong.next_difficulty == "intermediate"

    # Partially correct -> targeted follow-up.
    partial = decide_adaptive_next_step(
        latest_score=65.0,
        previous_scores=[65.0],
        current_difficulty="intermediate",
        questions_completed=1,
        max_questions=5,
        follow_ups_on_current_topic=0,
        max_follow_ups_per_topic=2,
        follow_up_recommended=True,
    )
    assert partial.action == "follow_up"

    # Follow-up cap prevents infinite follow-up loops.
    capped = decide_adaptive_next_step(
        latest_score=65.0,
        previous_scores=[65.0, 62.0],
        current_difficulty="intermediate",
        questions_completed=2,
        max_questions=5,
        follow_ups_on_current_topic=2,
        max_follow_ups_per_topic=2,
        follow_up_recommended=True,
    )
    assert capped.action == "advance_topic"

    # Repeated low scores -> move topic and lower difficulty.
    struggle = decide_adaptive_next_step(
        latest_score=30.0,
        previous_scores=[35.0, 30.0],
        current_difficulty="intermediate",
        questions_completed=2,
        max_questions=5,
        follow_ups_on_current_topic=1,
        max_follow_ups_per_topic=2,
        follow_up_recommended=True,
    )
    assert struggle.action == "advance_topic"
    assert struggle.next_difficulty == "beginner"

    # Hard cap on max questions always completes.
    done = decide_adaptive_next_step(
        latest_score=65.0,
        previous_scores=[65.0],
        current_difficulty="intermediate",
        questions_completed=5,
        max_questions=5,
        follow_ups_on_current_topic=0,
        max_follow_ups_per_topic=2,
        follow_up_recommended=True,
    )
    assert done.action == "complete"


async def test_workflow_start_and_duplicate_retry() -> None:
    dup_q = _make_question("Explain how a B-tree index speeds up lookups.")
    fresh_q = _make_question("When would PostgreSQL prefer a sequential scan over an index scan?")
    provider = ScriptedLLMProvider([dup_q, fresh_q])
    workflow = build_interview_workflow(provider, max_duplicate_retries=1)

    result = await workflow.ainvoke(
        {
            "mode": "start",
            "category": "Databases",
            "difficulty": "intermediate",
            "target_skills": ["PostgreSQL"],
            "missing_skills": ["PostgreSQL"],
            "previous_questions": ["Explain how a B-tree index speeds up lookups."],
            "max_questions": 3,
            "max_follow_ups_per_topic": 1,
        }
    )
    assert result["next_question"]["question_text"] == fresh_q.question_text
    assert result["is_complete"] is False
    assert len(result["llm_runs"]) == 2


async def test_workflow_raises_when_duplicates_exhaust_retries() -> None:
    dup_q = _make_question("Explain ACID properties in relational databases.")
    provider = ScriptedLLMProvider([dup_q, dup_q])
    workflow = build_interview_workflow(provider, max_duplicate_retries=1)

    with pytest.raises(LLMInvalidOutputError):
        await workflow.ainvoke(
            {
                "mode": "start",
                "category": "Databases",
                "difficulty": "beginner",
                "previous_questions": ["Explain ACID properties in relational databases."],
            }
        )


async def test_workflow_submit_answer_follow_up_and_completion() -> None:
    # First answer is partial -> triggers adaptive follow-up.
    provider_follow = ScriptedLLMProvider(
        [
            _make_eval(65.0, follow_up=True),
            _make_question("How does write amplification affect PostgreSQL indexes?"),
        ]
    )
    wf_follow = build_interview_workflow(provider_follow)
    follow_state = await wf_follow.ainvoke(
        {
            "mode": "submit_answer",
            "category": "Databases",
            "topics": ["PostgreSQL", "SQL"],
            "topic_index": 0,
            "current_topic": "PostgreSQL",
            "difficulty": "intermediate",
            "current_question": {
                "question_text": "What is a B-tree index?",
                "topic": "PostgreSQL",
                "difficulty": "intermediate",
                "evaluation_criteria": ["Accuracy"],
                "expected_concepts": ["Sorted keys", "O(log n)"],
            },
            "previous_questions": ["What is a B-tree index?"],
            "latest_answer": "It stores keys in a sorted tree for faster lookups.",
            "questions_completed": 0,
            "max_questions": 3,
            "follow_ups_on_current_topic": 0,
            "max_follow_ups_per_topic": 2,
        }
    )
    assert follow_state["action"] == "follow_up"
    assert follow_state["next_question"]["question_type"] == "follow_up"
    assert follow_state["questions_completed"] == 1
    assert follow_state["is_complete"] is False

    # Answer reaching max_questions completes the interview deterministically.
    provider_done = ScriptedLLMProvider([_make_eval(85.0)])
    wf_done = build_interview_workflow(provider_done)
    done_state = await wf_done.ainvoke(
        {
            "mode": "submit_answer",
            "category": "Databases",
            "topics": ["PostgreSQL"],
            "topic_index": 0,
            "current_topic": "PostgreSQL",
            "difficulty": "intermediate",
            "current_question": {
                "question_text": "What is MVCC?",
                "topic": "PostgreSQL",
                "difficulty": "intermediate",
                "evaluation_criteria": ["Accuracy"],
                "expected_concepts": ["Snapshots"],
            },
            "previous_questions": ["What is MVCC?"],
            "latest_answer": "Multi-version concurrency control uses row versions.",
            "questions_completed": 2,
            "max_questions": 3,
            "follow_ups_on_current_topic": 0,
            "max_follow_ups_per_topic": 2,
        }
    )
    assert done_state["action"] == "complete"
    assert done_state["is_complete"] is True
    assert done_state["next_question"] is None
