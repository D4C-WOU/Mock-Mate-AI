from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.document_processing.extractor import normalize_skill_name
from app.ai.evaluation.report_generator import build_deterministic_report_data
from app.ai.evaluation.rubric import to_score_decimal
from app.ai.guardrails.interview_guard import select_relevant_topics
from app.ai.llm.base import LLMError, LLMProvider
from app.ai.llm.factory import create_llm_provider
from app.ai.workflows.interview_workflow import (
    InterviewWorkflowState,
    build_interview_workflow,
)
from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models.answer_evaluation import InterviewEvaluation
from app.models.interview import InterviewSession
from app.models.interview_answer import InterviewAnswer
from app.models.interview_question import InterviewQuestion
from app.models.interview_report import InterviewReport
from app.models.user import User
from app.repositories.interview_repository import InterviewRepository
from app.repositories.job_description_repository import JobDescriptionRepository
from app.repositories.llm_run_repository import LLMRunRepository
from app.repositories.resume_repository import ResumeRepository
from app.observability.llm_runs import record_failed_llm_run, record_llm_run
from app.schemas.interview import (
    InterviewAnswerSubmitRequest,
    InterviewStartRequest,
)


def _truncate(text: str | None, limit: int = 3000) -> str:
    if not text:
        return ""
    return text.strip()[:limit]


class InterviewService:
    """Coordinates personalized interview lifecycle, LangGraph execution, and persistence."""

    def __init__(
        self,
        *,
        interview_repository: InterviewRepository | None = None,
        resume_repository: ResumeRepository | None = None,
        job_repository: JobDescriptionRepository | None = None,
        llm_run_repository: LLMRunRepository | None = None,
        llm_provider: LLMProvider | None = None,
        min_questions_to_complete: int | None = None,
        max_follow_ups_per_topic: int | None = None,
        default_max_questions: int | None = None,
    ) -> None:
        self.interview_repository = interview_repository or InterviewRepository()
        self.resume_repository = resume_repository or ResumeRepository()
        self.job_repository = job_repository or JobDescriptionRepository()
        self.llm_run_repository = llm_run_repository or LLMRunRepository()
        self._llm_provider = llm_provider
        self.min_questions_to_complete = (
            min_questions_to_complete
            if min_questions_to_complete is not None
            else settings.interview_min_questions_to_complete
        )
        self.max_follow_ups_per_topic = (
            max_follow_ups_per_topic
            if max_follow_ups_per_topic is not None
            else settings.interview_max_follow_ups_per_topic
        )
        self.default_max_questions = (
            default_max_questions
            if default_max_questions is not None
            else settings.interview_default_max_questions
        )

    def _get_provider(self) -> LLMProvider:
        if self._llm_provider is None:
            self._llm_provider = create_llm_provider()
        return self._llm_provider

    async def _load_context(
        self,
        session: AsyncSession,
        user: User,
        *,
        resume_id: uuid.UUID | None,
        job_description_id: uuid.UUID | None,
        category: str,
    ) -> dict[str, Any]:
        resume_text = ""
        job_text = ""
        job_title = f"{category} Interview"
        demonstrated_skills: list[str] = []
        jd_required_skills: list[str] = []
        jd_preferred_skills: list[str] = []

        if resume_id is not None:
            resume = await self.resume_repository.get_by_id_for_user(session, resume_id, user.id)
            if resume is None:
                raise NotFoundError("Resume not found.", code="resume_not_found")
            resume_text = _truncate(resume.extracted_text)

        if user.candidate_profile is not None:
            candidate_skills = await self.resume_repository.list_candidate_skills(
                session,
                user.candidate_profile.id,
            )
            demonstrated_skills = [cs.skill.name for cs in candidate_skills]

        if job_description_id is not None:
            job = await self.job_repository.get_by_id_for_user(
                session,
                job_description_id,
                user.id,
                with_requirements=True,
            )
            if job is None:
                raise NotFoundError("Job description not found.", code="job_description_not_found")
            job_text = _truncate(job.raw_text)
            job_title = job.title
            for req in job.skill_requirements:
                if req.requirement_type == "preferred":
                    jd_preferred_skills.append(req.skill_name)
                else:
                    jd_required_skills.append(req.skill_name)

        demo_norms = {normalize_skill_name(name) for name in demonstrated_skills}
        all_jd_skills = [*jd_required_skills, *jd_preferred_skills]
        missing_skills = [
            skill for skill in all_jd_skills if normalize_skill_name(skill) not in demo_norms
        ]
        target_skills = list(dict.fromkeys([*jd_required_skills, *demonstrated_skills, *jd_preferred_skills]))
        topics = select_relevant_topics(
            category=category,
            target_skills=target_skills,
            missing_skills=missing_skills,
            resume_text=resume_text,
            job_text=job_text,
        )

        return {
            "resume_context": resume_text,
            "job_description_context": job_text,
            "job_title": job_title,
            "demonstrated_skills": demonstrated_skills,
            "missing_skills": missing_skills,
            "target_skills": target_skills,
            "topics": topics,
        }

    async def _persist_llm_runs(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        session_id: uuid.UUID | None,
        runs: list[dict[str, Any]],
    ) -> None:
        if self.llm_run_repository is not None:
            # Test/custom double: preserve its behavior.
            for run in runs:
                await self.llm_run_repository.create(
                    session,
                    user_id=user_id,
                    session_id=session_id,
                    operation=str(run["operation"]),
                    provider=str(run["provider"]),
                    model=str(run["model"]),
                    latency_ms=run.get("latency_ms"),
                    input_tokens=run.get("input_tokens"),
                    output_tokens=run.get("output_tokens"),
                    estimated_cost=run.get("estimated_cost"),
                    success=bool(run.get("success", True)),
                    error_type=run.get("error_type"),
                )
            return
        # Production: single non-fatal recorder (savepoint-isolated).
        for run in runs:
            await record_llm_run(
                session,
                user_id=user_id,
                session_id=session_id,
                operation=str(run["operation"]),
                provider=str(run["provider"]),
                model=str(run["model"]),
                latency_ms=run.get("latency_ms"),
                input_tokens=run.get("input_tokens"),
                output_tokens=run.get("output_tokens"),
                estimated_cost=run.get("estimated_cost"),
                success=bool(run.get("success", True)),
                error_type=run.get("error_type"),
            )

    async def _record_failed_run(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        session_id: uuid.UUID | None,
        operation: str,
        exc: LLMError,
    ) -> None:
        if self.llm_run_repository is not None:
            await self.llm_run_repository.create(
                session,
                user_id=user_id,
                session_id=session_id,
                operation=operation,
                provider=exc.provider,
                model=exc.model,
                latency_ms=exc.latency_ms,
                input_tokens=None,
                output_tokens=None,
                estimated_cost=None,
                success=False,
                error_type=exc.error_type,
            )
        else:
            await record_failed_llm_run(
                session,
                operation=operation,
                provider=exc.provider,
                model=exc.model,
                latency_ms=exc.latency_ms,
                error_type=exc.error_type,
                user_id=user_id,
                session_id=session_id,
            )
        await session.commit()

    def _count_follow_ups_on_current_topic(
        self,
        questions: list[InterviewQuestion],
    ) -> int:
        if not questions:
            return 0
        current_topic = questions[-1].topic.lower()
        count = 0
        for question in reversed(questions):
            if question.topic.lower() != current_topic:
                break
            if question.is_follow_up:
                count += 1
        return count

    def _build_report_payload_from_session(
        self,
        interview: InterviewSession,
        job_title: str,
    ) -> dict[str, Any]:
        answers_by_q = {ans.question_id: ans for ans in interview.answers}
        eval_items: list[dict[str, Any]] = []
        for question in sorted(interview.questions, key=lambda q: q.sequence_number):
            answer = answers_by_q.get(question.id)
            if answer is None or answer.evaluation is None:
                continue
            ev = answer.evaluation
            eval_items.append(
                {
                    "question_id": question.id,
                    "sequence_number": question.sequence_number,
                    "topic": question.topic,
                    "skill_name": question.skill.name if question.skill else question.topic,
                    "difficulty": question.difficulty,
                    "overall_score": ev.overall_score,
                    "strengths": list(ev.strengths or []),
                    "weaknesses": list(ev.incorrect_statements or []),
                    "missing_concepts": list(ev.missing_concepts or []),
                }
            )
        return build_deterministic_report_data(
            job_title=job_title,
            category=interview.category,
            difficulty=interview.difficulty,
            question_evaluations=eval_items,
        )

    async def start_interview(
        self,
        session: AsyncSession,
        user: User,
        payload: InterviewStartRequest,
    ) -> tuple[InterviewSession, InterviewQuestion]:
        context = await self._load_context(
            session,
            user,
            resume_id=payload.resume_id,
            job_description_id=payload.job_description_id,
            category=payload.category,
        )
        max_questions = payload.max_questions or self.default_max_questions
        title = payload.title or f"{context['job_title']} — {payload.category}"

        provider = self._get_provider()
        workflow = build_interview_workflow(provider)
        initial_state: InterviewWorkflowState = {
            "mode": "start",
            "candidate_id": str(user.id),
            "category": payload.category,
            "resume_context": context["resume_context"],
            "job_description_context": context["job_description_context"],
            "demonstrated_skills": context["demonstrated_skills"],
            "missing_skills": context["missing_skills"],
            "target_skills": context["target_skills"],
            "topics": context["topics"],
            "topic_index": 0,
            "difficulty": payload.difficulty,
            "previous_questions": [],
            "previous_answers": [],
            "evaluation_results": [],
            "questions_completed": 0,
            "max_questions": max_questions,
            "follow_ups_on_current_topic": 0,
            "max_follow_ups_per_topic": self.max_follow_ups_per_topic,
            "is_follow_up": False,
        }

        try:
            result_state = await workflow.ainvoke(initial_state)
        except LLMError as exc:
            await self._record_failed_run(
                session,
                user_id=user.id,
                session_id=None,
                operation="generate_question",
                exc=exc,
            )
            raise

        next_q = result_state["next_question"]
        skill = await self.interview_repository.find_skill_by_normalized_name(
            session,
            normalize_skill_name(next_q["skill_evaluated"]),
        )
        interview = await self.interview_repository.create_session(
            session,
            user_id=user.id,
            resume_id=payload.resume_id,
            job_description_id=payload.job_description_id,
            title=title,
            category=payload.category,
            difficulty=payload.difficulty,
            max_questions=max_questions,
            status="in_progress",
            started_at=datetime.now(UTC),
        )
        question = await self.interview_repository.add_question(
            session,
            session_id=interview.id,
            sequence_number=1,
            question_text=next_q["question_text"],
            topic=next_q["topic"],
            skill_id=skill.id if skill else None,
            difficulty=next_q["difficulty"],
            question_type=next_q["question_type"],
            is_follow_up=False,
            parent_question_id=None,
            evaluation_criteria=list(next_q["evaluation_criteria"]),
            expected_concepts=list(next_q["expected_concepts"]),
        )
        interview.current_question_index = 1
        await self._persist_llm_runs(
            session,
            user_id=user.id,
            session_id=interview.id,
            runs=list(result_state.get("llm_runs") or []),
        )
        await session.commit()
        return interview, question

    async def list_interviews(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[InterviewSession], int]:
        return await self.interview_repository.list_for_user(
            session,
            user.id,
            limit=limit,
            offset=offset,
        )

    async def get_interview_detail(
        self,
        session: AsyncSession,
        user: User,
        interview_id: uuid.UUID,
    ) -> InterviewSession:
        interview = await self.interview_repository.get_by_id_for_user(
            session,
            interview_id,
            user.id,
            with_details=True,
        )
        if interview is None:
            raise NotFoundError("Interview not found.", code="interview_not_found")
        return interview

    async def submit_answer(
        self,
        session: AsyncSession,
        user: User,
        interview_id: uuid.UUID,
        payload: InterviewAnswerSubmitRequest,
    ) -> tuple[
        InterviewAnswer,
        InterviewEvaluation,
        str,
        str,
        str,
        InterviewQuestion | None,
        InterviewReport | None,
    ]:
        interview = await self.get_interview_detail(session, user, interview_id)
        if interview.status == "completed":
            raise ConflictError(
                "This interview has already been completed.",
                code="interview_already_completed",
            )

        questions = sorted(interview.questions, key=lambda q: q.sequence_number)
        if not questions:
            raise ConflictError("Interview has no active question.", code="no_active_question")

        if payload.question_id is not None:
            current_question = next(
                (q for q in questions if q.id == payload.question_id),
                None,
            )
            if current_question is None:
                raise NotFoundError(
                    "Question not found in this interview.",
                    code="question_not_found",
                )
        else:
            answered_ids = {ans.question_id for ans in interview.answers}
            current_question = next((q for q in questions if q.id not in answered_ids), None)
            if current_question is None:
                raise ConflictError(
                    "All generated questions have already been answered.",
                    code="no_unanswered_question",
                )

        if any(ans.question_id == current_question.id for ans in interview.answers):
            raise ConflictError(
                "An answer has already been submitted for this question.",
                code="duplicate_answer",
            )

        context = await self._load_context(
            session,
            user,
            resume_id=interview.resume_id,
            job_description_id=interview.job_description_id,
            category=interview.category,
        )
        topics = context["topics"]
        current_topic_idx = next(
            (idx for idx, t in enumerate(topics) if t.lower() == current_question.topic.lower()),
            0,
        )
        answers_by_q = {ans.question_id: ans for ans in interview.answers}
        previous_evals = [
            {
                "overall_score": float(answers_by_q[q.id].evaluation.overall_score),
                "missing_concepts": list(answers_by_q[q.id].evaluation.missing_concepts or []),
            }
            for q in questions
            if q.id in answers_by_q and answers_by_q[q.id].evaluation is not None
        ]

        provider = self._get_provider()
        workflow = build_interview_workflow(provider)
        state: InterviewWorkflowState = {
            "mode": "submit_answer",
            "interview_id": str(interview.id),
            "candidate_id": str(user.id),
            "category": interview.category,
            "resume_context": context["resume_context"],
            "job_description_context": context["job_description_context"],
            "demonstrated_skills": context["demonstrated_skills"],
            "missing_skills": context["missing_skills"],
            "target_skills": context["target_skills"],
            "topics": topics,
            "topic_index": current_topic_idx,
            "current_topic": current_question.topic,
            "difficulty": current_question.difficulty,
            "current_question": {
                "question_text": current_question.question_text,
                "topic": current_question.topic,
                "difficulty": current_question.difficulty,
                "evaluation_criteria": list(current_question.evaluation_criteria or []),
                "expected_concepts": list(current_question.expected_concepts or []),
            },
            "previous_questions": [q.question_text for q in questions],
            "previous_answers": [ans.answer_text for ans in interview.answers],
            "evaluation_results": previous_evals,
            "latest_answer": payload.answer_text,
            "questions_completed": len(interview.answers),
            "max_questions": interview.max_questions,
            "follow_ups_on_current_topic": self._count_follow_ups_on_current_topic(questions),
            "max_follow_ups_per_topic": self.max_follow_ups_per_topic,
        }

        try:
            result_state = await workflow.ainvoke(state)
        except LLMError as exc:
            await self._record_failed_run(
                session,
                user_id=user.id,
                session_id=interview.id,
                operation="evaluate_answer",
                exc=exc,
            )
            raise

        answer = await self.interview_repository.add_answer(
            session,
            session_id=interview.id,
            question_id=current_question.id,
            user_id=user.id,
            answer_text=payload.answer_text,
        )
        eval_data = result_state["latest_evaluation"]
        feedback_evidence = [eval_data["technical_feedback"], *eval_data.get("suggested_improvements", [])]
        evaluation = await self.interview_repository.add_evaluation(
            session,
            answer_id=answer.id,
            correctness_score=to_score_decimal(eval_data["correctness_score"]),
            conceptual_understanding_score=to_score_decimal(
                eval_data["conceptual_understanding_score"]
            ),
            completeness_score=to_score_decimal(eval_data["completeness_score"]),
            depth_score=to_score_decimal(eval_data["depth_score"]),
            communication_score=to_score_decimal(eval_data["communication_score"]),
            overall_score=to_score_decimal(eval_data["overall_score"]),
            strengths=list(eval_data.get("strengths") or []),
            missing_concepts=list(eval_data.get("missing_concepts") or []),
            incorrect_statements=list(
                eval_data.get("weaknesses") or eval_data.get("incorrect_statements") or []
            ),
            evidence=feedback_evidence,
            ideal_answer=eval_data.get("ideal_answer"),
            follow_up_recommended=bool(eval_data.get("follow_up_recommended", False)),
            model_name=str(eval_data.get("model_name") or provider.model_name),
        )
        await self._persist_llm_runs(
            session,
            user_id=user.id,
            session_id=interview.id,
            runs=list(result_state.get("llm_runs") or []),
        )

        # Keep in-memory relation synced for deterministic report aggregation.
        answer.evaluation = evaluation
        if answer not in interview.answers:
            interview.answers.append(answer)

        next_question_record: InterviewQuestion | None = None
        report_record: InterviewReport | None = None
        action = str(result_state.get("action") or "complete")
        decision_reason = str(result_state.get("decision_reason") or "")

        if result_state.get("is_complete") or not result_state.get("next_question"):
            interview.status = "completed"
            interview.completed_at = datetime.now(UTC)
            report_record = await self.interview_repository.get_report_by_session_id(
                session,
                interview.id,
            )
            if report_record is None:
                report_payload = self._build_report_payload_from_session(
                    interview,
                    context["job_title"],
                )
                report_record = await self.interview_repository.create_report(
                    session,
                    session_id=interview.id,
                    **report_payload,
                )
        else:
            next_q = result_state["next_question"]
            skill = await self.interview_repository.find_skill_by_normalized_name(
                session,
                normalize_skill_name(next_q["skill_evaluated"]),
            )
            is_follow_up = action == "follow_up"
            next_question_record = await self.interview_repository.add_question(
                session,
                session_id=interview.id,
                sequence_number=len(questions) + 1,
                question_text=next_q["question_text"],
                topic=next_q["topic"],
                skill_id=skill.id if skill else None,
                difficulty=next_q["difficulty"],
                question_type=next_q["question_type"],
                is_follow_up=is_follow_up,
                parent_question_id=current_question.id if is_follow_up else None,
                evaluation_criteria=list(next_q["evaluation_criteria"]),
                expected_concepts=list(next_q["expected_concepts"]),
            )
            interview.current_question_index = next_question_record.sequence_number

        await session.commit()
        return (
            answer,
            evaluation,
            action,
            decision_reason,
            interview.status,
            next_question_record,
            report_record,
        )

    async def complete_interview(
        self,
        session: AsyncSession,
        user: User,
        interview_id: uuid.UUID,
    ) -> InterviewReport:
        interview = await self.get_interview_detail(session, user, interview_id)

        existing_report = await self.interview_repository.get_report_by_session_id(
            session,
            interview.id,
        )
        if existing_report is not None:
            return existing_report

        required_min = min(self.min_questions_to_complete, interview.max_questions)
        if len(interview.answers) < required_min:
            raise ConflictError(
                f"At least {required_min} answered question(s) are required before "
                "completing this interview.",
                code="minimum_questions_not_met",
            )

        context = await self._load_context(
            session,
            user,
            resume_id=interview.resume_id,
            job_description_id=interview.job_description_id,
            category=interview.category,
        )
        report_payload = self._build_report_payload_from_session(interview, context["job_title"])
        report = await self.interview_repository.create_report(
            session,
            session_id=interview.id,
            **report_payload,
        )
        interview.status = "completed"
        interview.completed_at = interview.completed_at or datetime.now(UTC)
        await session.commit()
        return report

    async def get_report(
        self,
        session: AsyncSession,
        user: User,
        interview_id: uuid.UUID,
    ) -> InterviewReport:
        interview = await self.get_interview_detail(session, user, interview_id)
        report = await self.interview_repository.get_report_by_session_id(session, interview.id)
        if report is None:
            raise NotFoundError(
                "Report is not available yet for this interview.",
                code="report_not_found",
            )
        return report
