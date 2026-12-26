from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.answer_evaluation import InterviewEvaluation
from app.models.user import User
from app.repositories.evaluation_repository import EvaluationRepository
from app.repositories.interview_repository import InterviewRepository


class EvaluationService:
    """Owner-scoped retrieval of interview answer evaluations."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepository | None = None,
        interview_repository: InterviewRepository | None = None,
    ) -> None:
        self.evaluation_repository = evaluation_repository or EvaluationRepository()
        self.interview_repository = interview_repository or InterviewRepository()

    async def get_evaluation(
        self,
        session: AsyncSession,
        user: User,
        evaluation_id: uuid.UUID,
    ) -> InterviewEvaluation:
        evaluation = await self.evaluation_repository.get_by_id_for_user(
            session,
            evaluation_id,
            user.id,
        )
        if evaluation is None:
            raise NotFoundError("Evaluation not found.", code="evaluation_not_found")
        return evaluation

    async def list_evaluations_for_interview(
        self,
        session: AsyncSession,
        user: User,
        interview_id: uuid.UUID,
    ) -> list[InterviewEvaluation]:
        interview = await self.interview_repository.get_by_id_for_user(
            session,
            interview_id,
            user.id,
        )
        if interview is None:
            raise NotFoundError("Interview not found.", code="interview_not_found")
        return await self.evaluation_repository.list_for_interview_and_user(
            session,
            interview_id,
            user.id,
        )
