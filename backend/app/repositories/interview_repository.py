from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.answer_evaluation import InterviewEvaluation
from app.models.interview import InterviewSession
from app.models.interview_answer import InterviewAnswer
from app.models.interview_question import InterviewQuestion
from app.models.interview_report import InterviewReport
from app.models.skill import Skill


class InterviewRepository:
    """Owner-scoped async data-access methods for interviews, questions, answers, and reports."""

    async def create_session(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        resume_id: uuid.UUID | None,
        job_description_id: uuid.UUID | None,
        title: str,
        category: str,
        difficulty: str,
        max_questions: int,
        status: str = "in_progress",
        started_at: datetime | None = None,
    ) -> InterviewSession:
        interview = InterviewSession(
            user_id=user_id,
            resume_id=resume_id,
            job_description_id=job_description_id,
            title=title,
            category=category,
            difficulty=difficulty,
            max_questions=max_questions,
            status=status,
            current_question_index=0,
            started_at=started_at,
        )
        session.add(interview)
        await session.flush()
        return interview

    async def get_by_id_for_user(
        self,
        session: AsyncSession,
        interview_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        with_details: bool = False,
    ) -> InterviewSession | None:
        stmt = select(InterviewSession).where(
            InterviewSession.id == interview_id,
            InterviewSession.user_id == user_id,
        )
        if with_details:
            stmt = stmt.options(
                selectinload(InterviewSession.questions).selectinload(InterviewQuestion.skill),
                selectinload(InterviewSession.answers).selectinload(InterviewAnswer.evaluation),
                selectinload(InterviewSession.report),
            )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[InterviewSession], int]:
        count_stmt = (
            select(func.count())
            .select_from(InterviewSession)
            .where(InterviewSession.user_id == user_id)
        )
        total = int((await session.execute(count_stmt)).scalar_one())

        stmt = (
            select(InterviewSession)
            .where(InterviewSession.user_id == user_id)
            .order_by(InterviewSession.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await session.execute(stmt)).scalars().all())
        return items, total

    async def find_skill_by_normalized_name(
        self,
        session: AsyncSession,
        normalized_name: str,
    ) -> Skill | None:
        stmt = select(Skill).where(Skill.normalized_name == normalized_name)
        return (await session.execute(stmt)).scalar_one_or_none()

    async def add_question(
        self,
        session: AsyncSession,
        *,
        session_id: uuid.UUID,
        sequence_number: int,
        question_text: str,
        topic: str,
        skill_id: uuid.UUID | None,
        difficulty: str,
        question_type: str,
        is_follow_up: bool,
        parent_question_id: uuid.UUID | None,
        evaluation_criteria: list[str],
        expected_concepts: list[str],
    ) -> InterviewQuestion:
        question = InterviewQuestion(
            session_id=session_id,
            sequence_number=sequence_number,
            question_text=question_text,
            topic=topic,
            skill_id=skill_id,
            difficulty=difficulty,
            question_type=question_type,
            is_follow_up=is_follow_up,
            parent_question_id=parent_question_id,
            evaluation_criteria=evaluation_criteria,
            expected_concepts=expected_concepts,
        )
        session.add(question)
        await session.flush()
        return question

    async def add_answer(
        self,
        session: AsyncSession,
        *,
        session_id: uuid.UUID,
        question_id: uuid.UUID,
        user_id: uuid.UUID,
        answer_text: str,
    ) -> InterviewAnswer:
        answer = InterviewAnswer(
            session_id=session_id,
            question_id=question_id,
            user_id=user_id,
            answer_text=answer_text,
        )
        session.add(answer)
        await session.flush()
        return answer

    async def add_evaluation(
        self,
        session: AsyncSession,
        *,
        answer_id: uuid.UUID,
        correctness_score: Decimal,
        conceptual_understanding_score: Decimal,
        completeness_score: Decimal,
        depth_score: Decimal,
        communication_score: Decimal,
        overall_score: Decimal,
        strengths: list[Any],
        missing_concepts: list[Any],
        incorrect_statements: list[Any],
        evidence: list[Any],
        ideal_answer: str | None,
        follow_up_recommended: bool,
        model_name: str,
    ) -> InterviewEvaluation:
        evaluation = InterviewEvaluation(
            answer_id=answer_id,
            correctness_score=correctness_score,
            conceptual_understanding_score=conceptual_understanding_score,
            completeness_score=completeness_score,
            depth_score=depth_score,
            communication_score=communication_score,
            overall_score=overall_score,
            strengths=strengths,
            missing_concepts=missing_concepts,
            incorrect_statements=incorrect_statements,
            evidence=evidence,
            ideal_answer=ideal_answer,
            follow_up_recommended=follow_up_recommended,
            model_name=model_name,
        )
        session.add(evaluation)
        await session.flush()
        return evaluation

    async def get_report_by_session_id(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
    ) -> InterviewReport | None:
        stmt = select(InterviewReport).where(InterviewReport.session_id == session_id)
        return (await session.execute(stmt)).scalar_one_or_none()

    async def create_report(
        self,
        session: AsyncSession,
        *,
        session_id: uuid.UUID,
        overall_score: Decimal,
        topic_performance: dict[str, Any],
        strengths: list[Any],
        weak_areas: list[Any],
        missed_concepts: list[Any],
        study_plan: list[Any],
    ) -> InterviewReport:
        report = InterviewReport(
            session_id=session_id,
            overall_score=overall_score,
            topic_performance=topic_performance,
            strengths=strengths,
            weak_areas=weak_areas,
            missed_concepts=missed_concepts,
            study_plan=study_plan,
        )
        session.add(report)
        await session.flush()
        return report
