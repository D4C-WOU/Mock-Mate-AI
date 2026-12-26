from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_current_user,
    get_evaluation_service,
    get_interview_service,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.evaluation import EvaluationResponse
from app.schemas.interview import (
    InterviewAnswerProgressionResponse,
    InterviewAnswerResponse,
    InterviewAnswerSubmitRequest,
    InterviewDetailResponse,
    InterviewListResponse,
    InterviewQuestionResponse,
    InterviewReportResponse,
    InterviewSessionResponse,
    InterviewStartRequest,
)
from app.services.evaluation_service import EvaluationService
from app.services.interview_service import InterviewService

router = APIRouter(prefix="/interviews", tags=["interviews"])


def _to_detail_response(interview: object) -> InterviewDetailResponse:
    questions = sorted(getattr(interview, "questions", []), key=lambda q: q.sequence_number)
    answers = getattr(interview, "answers", [])
    answered_ids = {ans.question_id for ans in answers}
    current_q = next((q for q in questions if q.id not in answered_ids), None)
    return InterviewDetailResponse(
        id=interview.id,
        resume_id=interview.resume_id,
        job_description_id=interview.job_description_id,
        title=interview.title,
        category=interview.category,
        difficulty=interview.difficulty,
        status=interview.status,
        current_question_index=interview.current_question_index,
        max_questions=interview.max_questions,
        started_at=interview.started_at,
        completed_at=interview.completed_at,
        created_at=interview.created_at,
        questions_answered=len(answers),
        current_question=(
            InterviewQuestionResponse.model_validate(current_q) if current_q is not None else None
        ),
        questions=[InterviewQuestionResponse.model_validate(q) for q in questions],
        answers=[InterviewAnswerResponse.model_validate(a) for a in answers],
        has_report=getattr(interview, "report", None) is not None,
    )


@router.post(
    "",
    response_model=InterviewDetailResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def start_interview(
    payload: InterviewStartRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    interview_service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewDetailResponse:
    """Start a personalized adaptive technical interview and generate its first question."""
    interview, first_question = await interview_service.start_interview(db, current_user, payload)
    q_resp = InterviewQuestionResponse.model_validate(first_question)
    return InterviewDetailResponse(
        id=interview.id,
        resume_id=interview.resume_id,
        job_description_id=interview.job_description_id,
        title=interview.title,
        category=interview.category,
        difficulty=interview.difficulty,
        status=interview.status,
        current_question_index=interview.current_question_index,
        max_questions=interview.max_questions,
        started_at=interview.started_at,
        completed_at=interview.completed_at,
        created_at=interview.created_at,
        questions_answered=0,
        current_question=q_resp,
        questions=[q_resp],
        answers=[],
        has_report=False,
    )


@router.get(
    "",
    response_model=InterviewListResponse,
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def list_interviews(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    interview_service: Annotated[InterviewService, Depends(get_interview_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InterviewListResponse:
    """List interviews belonging to the authenticated user."""
    items, total = await interview_service.list_interviews(
        db,
        current_user,
        limit=limit,
        offset=offset,
    )
    return InterviewListResponse(
        items=[InterviewSessionResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{interview_id}",
    response_model=InterviewDetailResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def get_interview(
    interview_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    interview_service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewDetailResponse:
    """Return owned interview details and current progress (without internal rubrics)."""
    interview = await interview_service.get_interview_detail(db, current_user, interview_id)
    return _to_detail_response(interview)


@router.post(
    "/{interview_id}/answer",
    response_model=InterviewAnswerProgressionResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
    },
)
async def submit_answer(
    interview_id: uuid.UUID,
    payload: InterviewAnswerSubmitRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    interview_service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewAnswerProgressionResponse:
    """Submit an answer, evaluate it via rubric, and advance the adaptive interview."""
    (
        answer,
        evaluation,
        action,
        decision_reason,
        interview_status,
        next_question,
        report,
    ) = await interview_service.submit_answer(db, current_user, interview_id, payload)
    return InterviewAnswerProgressionResponse(
        answer=InterviewAnswerResponse.model_validate(answer),
        evaluation=EvaluationResponse.model_validate(evaluation),
        action=action,
        decision_reason=decision_reason,
        interview_status=interview_status,
        next_question=(
            InterviewQuestionResponse.model_validate(next_question)
            if next_question is not None
            else None
        ),
        report=InterviewReportResponse.model_validate(report) if report is not None else None,
    )


@router.post(
    "/{interview_id}/complete",
    response_model=InterviewReportResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
    },
)
async def complete_interview(
    interview_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    interview_service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewReportResponse:
    """Complete an interview (when minimum answers are met) and return its report."""
    report = await interview_service.complete_interview(db, current_user, interview_id)
    return InterviewReportResponse.model_validate(report)


@router.get(
    "/{interview_id}/report",
    response_model=InterviewReportResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def get_interview_report(
    interview_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    interview_service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewReportResponse:
    """Retrieve the final report for an owned interview."""
    report = await interview_service.get_report(db, current_user, interview_id)
    return InterviewReportResponse.model_validate(report)


@router.get(
    "/{interview_id}/evaluations",
    response_model=list[EvaluationResponse],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def list_interview_evaluations(
    interview_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    evaluation_service: Annotated[EvaluationService, Depends(get_evaluation_service)],
) -> list[EvaluationResponse]:
    """List evaluations for an owned interview."""
    evaluations = await evaluation_service.list_evaluations_for_interview(
        db,
        current_user,
        interview_id,
    )
    return [EvaluationResponse.model_validate(ev) for ev in evaluations]
