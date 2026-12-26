from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.answer_evaluation import InterviewEvaluation
from app.models.interview import InterviewSession
from app.models.interview_answer import InterviewAnswer


class EvaluationRepository:
    """Owner-scoped async data-access methods for InterviewEvaluation records."""

    async def get_by_id_for_user(
        self,
        session: AsyncSession,
        evaluation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> InterviewEvaluation | None:
        stmt = (
            select(InterviewEvaluation)
            .join(InterviewAnswer, InterviewEvaluation.answer_id == InterviewAnswer.id)
            .join(InterviewSession, InterviewAnswer.session_id == InterviewSession.id)
            .where(
                InterviewEvaluation.id == evaluation_id,
                InterviewSession.user_id == user_id,
            )
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def list_for_interview_and_user(
        self,
        session: AsyncSession,
        interview_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[InterviewEvaluation]:
        stmt = (
            select(InterviewEvaluation)
            .join(InterviewAnswer, InterviewEvaluation.answer_id == InterviewAnswer.id)
            .join(InterviewSession, InterviewAnswer.session_id == InterviewSession.id)
            .where(
                InterviewSession.id == interview_id,
                InterviewSession.user_id == user_id,
            )
            .order_by(InterviewEvaluation.created_at.asc())
        )
        return list((await session.execute(stmt)).scalars().all())
