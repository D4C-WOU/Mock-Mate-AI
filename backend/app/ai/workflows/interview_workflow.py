from __future__ import annotations

from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.ai.evaluation.rubric import GeneratedQuestionOutput
from app.ai.evaluation.scorer import evaluate_answer_with_llm
from app.ai.guardrails.interview_guard import (
    decide_adaptive_next_step,
    is_duplicate_question,
    select_relevant_topics,
)
from app.ai.llm.base import LLMError, LLMInvalidOutputError, LLMProvider
from app.ai.prompts.interviewer import INTERVIEWER_SYSTEM_PROMPT, build_question_prompt
from app.ai.retrieval.context_builder import ContextBuilder, render_sources
from app.ai.retrieval.retriever import RetrievedChunk
from app.core.config import settings

WorkflowMode = Literal["start", "submit_answer", "complete"]


class InterviewWorkflowState(TypedDict, total=False):
    mode: WorkflowMode
    interview_id: str
    candidate_id: str
    category: str
    resume_context: str
    job_description_context: str
    demonstrated_skills: list[str]
    missing_skills: list[str]
    target_skills: list[str]
    topics: list[str]
    topic_index: int
    current_topic: str
    difficulty: str
    current_question: dict[str, Any] | None
    previous_questions: list[str]
    previous_answers: list[str]
    evaluation_results: list[dict[str, Any]]
    latest_answer: str | None
    latest_evaluation: dict[str, Any] | None
    questions_completed: int
    max_questions: int
    follow_ups_on_current_topic: int
    max_follow_ups_per_topic: int
    is_follow_up: bool
    action: str
    decision_reason: str
    is_complete: bool
    next_question: dict[str, Any] | None
    llm_runs: list[dict[str, Any]]
    retrieved_context: str
    retrieved_sources: list[dict[str, Any]]


def _record_success(
    state: InterviewWorkflowState,
    *,
    operation: str,
    provider: str,
    model: str,
    latency_ms: int,
    input_tokens: int | None,
    output_tokens: int | None,
    estimated_cost: Any,
) -> list[dict[str, Any]]:
    runs = list(state.get("llm_runs", []))
    runs.append(
        {
            "operation": operation,
            "provider": provider,
            "model": model,
            "latency_ms": latency_ms,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_cost": estimated_cost,
            "success": True,
            "error_type": None,
        }
    )
    return runs


def _record_failure(
    state: InterviewWorkflowState,
    *,
    operation: str,
    exc: LLMError,
) -> list[dict[str, Any]]:
    runs = list(state.get("llm_runs", []))
    runs.append(
        {
            "operation": operation,
            "provider": exc.provider,
            "model": exc.model,
            "latency_ms": exc.latency_ms,
            "input_tokens": None,
            "output_tokens": None,
            "estimated_cost": None,
            "success": False,
            "error_type": exc.error_type,
        }
    )
    return runs


def build_interview_workflow(
    provider: LLMProvider,
    *,
    max_duplicate_retries: int = 2,
    retriever: Any | None = None,
) -> Any:
    """Build a deterministic LangGraph StateGraph for adaptive technical interviews.

    Database persistence stays outside the graph in InterviewService; this graph
    handles context preparation, evaluation, adaptive routing, and question generation.
    """

    def prepare_context(state: InterviewWorkflowState) -> InterviewWorkflowState:
        topics = list(state.get("topics") or [])
        if not topics:
            topics = select_relevant_topics(
                category=state["category"],
                target_skills=list(state.get("target_skills") or []),
                missing_skills=list(state.get("missing_skills") or []),
                resume_text=state.get("resume_context"),
                job_text=state.get("job_description_context"),
            )
        topic_index = min(int(state.get("topic_index") or 0), max(0, len(topics) - 1))
        current_topic = state.get("current_topic") or topics[topic_index]
        return {
            "topics": topics,
            "topic_index": topic_index,
            "current_topic": current_topic,
            "previous_questions": list(state.get("previous_questions") or []),
            "previous_answers": list(state.get("previous_answers") or []),
            "evaluation_results": list(state.get("evaluation_results") or []),
            "llm_runs": list(state.get("llm_runs") or []),
            "is_complete": bool(state.get("is_complete", False)),
        }

    async def _retrieve(state: InterviewWorkflowState) -> dict[str, Any]:
        user_id = state.get("candidate_id")
        query_text = " ".join(
            filter(
                None,
                [
                    state.get("category"),
                    state.get("current_topic"),
                    " ".join(state.get("target_skills") or []),
                    " ".join(state.get("missing_skills") or []),
                ],
            )
        )

        if retriever is None or not user_id:
            return {"retrieved_context": "", "retrieved_sources": []}

        try:
            import uuid

            parsed_user_id = uuid.UUID(str(user_id))
        except (ValueError, TypeError):
            return {"retrieved_context": "", "retrieved_sources": []}

        try:
            from app.db.session import get_session_factory

            session_factory = get_session_factory()
            async with session_factory() as session:
                retrieved = await retriever.search(
                    session,
                    query_text=query_text,
                    user_id=parsed_user_id,
                    document_types=["knowledge", "resume", "job_description"],
                    record=True,
                )
                await session.commit()
            context = ContextBuilder().assemble(retrieved, method="hybrid")
            return {
                "retrieved_context": ContextBuilder.render_for_prompt(context),
                "retrieved_sources": render_sources(context),
            }
        except Exception:
            # Retrieval must never break the interview workflow.
            return {"retrieved_context": "", "retrieved_sources": []}

    async def retrieve_context(state: InterviewWorkflowState) -> InterviewWorkflowState:
        return await _retrieve(state)

    async def retrieve_context_advance(state: InterviewWorkflowState) -> InterviewWorkflowState:
        """Retrieve for a newly advanced/follow-up topic; routes to generate_question."""
        return await _retrieve(state)

    def route_after_context(state: InterviewWorkflowState) -> str:
        mode = state.get("mode", "start")
        if mode == "submit_answer":
            return "evaluate_answer"
        if mode == "complete":
            return "complete_interview"
        return "generate_question"

    async def evaluate_answer(state: InterviewWorkflowState) -> InterviewWorkflowState:
        current_question = state.get("current_question")
        answer_text = state.get("latest_answer") or ""
        if not current_question:
            raise ValueError("Cannot evaluate answer without current_question in state.")

        try:
            result = await evaluate_answer_with_llm(
                provider,
                question_text=current_question["question_text"],
                topic=current_question["topic"],
                difficulty=current_question["difficulty"],
                evaluation_criteria=list(current_question.get("evaluation_criteria") or []),
                expected_concepts=list(current_question.get("expected_concepts") or []),
                answer_text=answer_text,
                retrieved_context=state.get("retrieved_context"),
            )
        except LLMError:
            raise

        eval_payload = result.data.model_dump()
        eval_payload["model_name"] = result.model
        eval_payload["provider"] = result.provider

        evaluations = list(state.get("evaluation_results") or [])
        evaluations.append(eval_payload)
        answers = list(state.get("previous_answers") or [])
        answers.append(answer_text)

        return {
            "latest_evaluation": eval_payload,
            "evaluation_results": evaluations,
            "previous_answers": answers,
            "questions_completed": int(state.get("questions_completed") or 0) + 1,
            "llm_runs": _record_success(
                state,
                operation="evaluate_answer",
                provider=result.provider,
                model=result.model,
                latency_ms=result.latency_ms,
                input_tokens=result.usage.input_tokens,
                output_tokens=result.usage.output_tokens,
                estimated_cost=result.estimated_cost,
            ),
        }

    def decide_next_step(state: InterviewWorkflowState) -> InterviewWorkflowState:
        latest_eval = state.get("latest_evaluation") or {}
        previous_scores = [
            float(item.get("overall_score", 0.0))
            for item in (state.get("evaluation_results") or [])
        ]
        decision = decide_adaptive_next_step(
            latest_score=float(latest_eval.get("overall_score", 0.0)),
            previous_scores=previous_scores,
            current_difficulty=str(state.get("difficulty") or "intermediate"),
            questions_completed=int(state.get("questions_completed") or 0),
            max_questions=int(state.get("max_questions") or 5),
            follow_ups_on_current_topic=int(state.get("follow_ups_on_current_topic") or 0),
            max_follow_ups_per_topic=int(state.get("max_follow_ups_per_topic") or 2),
            follow_up_recommended=bool(latest_eval.get("follow_up_recommended", False)),
        )
        return {
            "action": decision.action,
            "difficulty": decision.next_difficulty,
            "decision_reason": decision.reason,
        }

    def route_after_decision(state: InterviewWorkflowState) -> str:
        action = state.get("action")
        if action == "follow_up":
            return "prepare_follow_up"
        if action == "advance_topic":
            return "advance_topic"
        return "complete_interview"

    def prepare_follow_up(state: InterviewWorkflowState) -> InterviewWorkflowState:
        return {
            "is_follow_up": True,
            "follow_ups_on_current_topic": int(state.get("follow_ups_on_current_topic") or 0) + 1,
        }

    def advance_topic(state: InterviewWorkflowState) -> InterviewWorkflowState:
        topics = list(state.get("topics") or [state["category"]])
        next_index = (int(state.get("topic_index") or 0) + 1) % len(topics)
        return {
            "is_follow_up": False,
            "topic_index": next_index,
            "current_topic": topics[next_index],
            "follow_ups_on_current_topic": 0,
        }

    async def generate_question(state: InterviewWorkflowState) -> InterviewWorkflowState:
        previous_questions = list(state.get("previous_questions") or [])
        is_follow_up = bool(state.get("is_follow_up", False))
        latest_eval = state.get("latest_evaluation") or {}
        runs = list(state.get("llm_runs") or [])

        operation = "generate_follow_up_question" if is_follow_up else "generate_question"
        extra_note = ""

        for attempt in range(max_duplicate_retries + 1):
            prompt = build_question_prompt(
                category=state["category"],
                topic=state["current_topic"],
                difficulty=state["difficulty"],
                is_follow_up=is_follow_up,
                resume_context=state.get("resume_context") or "",
                job_context=state.get("job_description_context") or "",
                demonstrated_skills=list(state.get("demonstrated_skills") or []),
                missing_skills=list(state.get("missing_skills") or []),
                previous_questions=previous_questions,
                latest_answer=state.get("latest_answer"),
                latest_missing_concepts=list(latest_eval.get("missing_concepts") or []),
                adaptive_reason=state.get("decision_reason"),
                retrieved_context=state.get("retrieved_context"),
            )
            if extra_note:
                prompt = f"{prompt}\n\n{extra_note}"

            system_prompt = INTERVIEWER_SYSTEM_PROMPT
            if state.get("retrieved_context"):
                from app.ai.guardrails.rag_guard import RAG_CONTEXT_SYSTEM_INSTRUCTION

                system_prompt = f"{INTERVIEWER_SYSTEM_PROMPT}\n\n{RAG_CONTEXT_SYSTEM_INSTRUCTION}"

            result = await provider.generate_structured(
                GeneratedQuestionOutput,
                system_prompt=system_prompt,
                user_prompt=prompt,
                operation=operation,
                temperature=0.4 if attempt == 0 else 0.7,
            )
            runs = _record_success(
                {**state, "llm_runs": runs},
                operation=operation,
                provider=result.provider,
                model=result.model,
                latency_ms=result.latency_ms,
                input_tokens=result.usage.input_tokens,
                output_tokens=result.usage.output_tokens,
                estimated_cost=result.estimated_cost,
            )

            candidate_q = result.data.model_dump()
            # Force follow-up metadata and target difficulty to stay consistent with graph state.
            candidate_q["difficulty"] = state["difficulty"]
            if is_follow_up:
                candidate_q["question_type"] = "follow_up"

            if not is_duplicate_question(candidate_q["question_text"], previous_questions):
                updated_prev = [*previous_questions, candidate_q["question_text"]]
                return {
                    "next_question": candidate_q,
                    "previous_questions": updated_prev,
                    "llm_runs": runs,
                    "is_complete": False,
                }

            extra_note = (
                "Your previous draft duplicated an earlier question. "
                "Generate a substantially different technical question on this topic."
            )

        raise LLMInvalidOutputError(
            "The AI provider repeatedly generated a duplicate question for this interview.",
            provider=provider.provider_name,
            model=provider.model_name,
        )

    def complete_interview(state: InterviewWorkflowState) -> InterviewWorkflowState:
        return {
            "is_complete": True,
            "action": "complete",
            "next_question": None,
            "decision_reason": state.get("decision_reason") or "Interview completed.",
        }

    graph = StateGraph(InterviewWorkflowState)
    graph.add_node("prepare_context", prepare_context)
    graph.add_node("retrieve_context", retrieve_context)
    graph.add_node("retrieve_context_advance", retrieve_context_advance)
    graph.add_node("evaluate_answer", evaluate_answer)
    graph.add_node("decide_next_step", decide_next_step)
    graph.add_node("prepare_follow_up", prepare_follow_up)
    graph.add_node("advance_topic", advance_topic)
    graph.add_node("generate_question", generate_question)
    graph.add_node("complete_interview", complete_interview)

    graph.add_edge(START, "prepare_context")
    graph.add_edge("prepare_context", "retrieve_context")
    graph.add_conditional_edges(
        "retrieve_context",
        route_after_context,
        {
            "generate_question": "generate_question",
            "evaluate_answer": "evaluate_answer",
            "complete_interview": "complete_interview",
        },
    )
    graph.add_edge("evaluate_answer", "decide_next_step")
    graph.add_conditional_edges(
        "decide_next_step",
        route_after_decision,
        {
            "prepare_follow_up": "prepare_follow_up",
            "advance_topic": "advance_topic",
            "complete_interview": "complete_interview",
        },
    )
    graph.add_edge("prepare_follow_up", "retrieve_context_advance")
    graph.add_edge("advance_topic", "retrieve_context_advance")
    graph.add_edge("retrieve_context_advance", "generate_question")
    graph.add_edge("generate_question", END)
    graph.add_edge("complete_interview", END)

    return graph.compile()
