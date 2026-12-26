from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_job_description_service
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.job_description import (
    JobDescriptionCreateRequest,
    JobDescriptionDetailResponse,
    JobDescriptionListResponse,
    JobDescriptionResponse,
    JobDescriptionUpdateRequest,
    SkillGapItemResponse,
    SkillGapResponse,
)
from app.services.job_description_service import JobDescriptionService

router = APIRouter(prefix="/job-descriptions", tags=["job-descriptions"])


@router.post(
    "",
    response_model=JobDescriptionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def create_job_description(
    payload: JobDescriptionCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    job_service: Annotated[JobDescriptionService, Depends(get_job_description_service)],
) -> JobDescriptionDetailResponse:
    """Create a job description and extract required/preferred skill requirements."""
    job = await job_service.create_job_description(db, current_user, payload)
    return JobDescriptionDetailResponse.model_validate(job)


@router.get(
    "",
    response_model=JobDescriptionListResponse,
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def list_job_descriptions(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    job_service: Annotated[JobDescriptionService, Depends(get_job_description_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JobDescriptionListResponse:
    """List job descriptions belonging to the authenticated user."""
    items, total = await job_service.list_job_descriptions(
        db,
        current_user,
        limit=limit,
        offset=offset,
    )
    return JobDescriptionListResponse(
        items=[JobDescriptionResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{job_id}",
    response_model=JobDescriptionDetailResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def get_job_description(
    job_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    job_service: Annotated[JobDescriptionService, Depends(get_job_description_service)],
) -> JobDescriptionDetailResponse:
    """Fetch an owned job description and its extracted skill requirements."""
    job = await job_service.get_job_description(db, current_user, job_id)
    return JobDescriptionDetailResponse.model_validate(job)


@router.patch(
    "/{job_id}",
    response_model=JobDescriptionDetailResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def update_job_description(
    job_id: uuid.UUID,
    payload: JobDescriptionUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    job_service: Annotated[JobDescriptionService, Depends(get_job_description_service)],
) -> JobDescriptionDetailResponse:
    """Update an owned job description (re-extracts skills if raw_text changes)."""
    job = await job_service.update_job_description(db, current_user, job_id, payload)
    return JobDescriptionDetailResponse.model_validate(job)


@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def delete_job_description(
    job_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    job_service: Annotated[JobDescriptionService, Depends(get_job_description_service)],
) -> Response:
    """Delete an owned job description and its skill requirements."""
    await job_service.delete_job_description(db, current_user, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{job_id}/skill-gap",
    response_model=SkillGapResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def get_skill_gap(
    job_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    job_service: Annotated[JobDescriptionService, Depends(get_job_description_service)],
) -> SkillGapResponse:
    """Compare the user's extracted resume skills against a job description."""
    gap, candidate_count, required_count, preferred_count = await job_service.analyze_skill_gap(
        db,
        current_user,
        job_id,
    )
    return SkillGapResponse(
        job_description_id=job_id,
        candidate_skill_count=candidate_count,
        required_count=required_count,
        preferred_count=preferred_count,
        matched_skills=[
            SkillGapItemResponse(
                skill_name=item.skill_name,
                normalized_name=item.normalized_name,
                requirement_type=item.requirement_type,
                priority=item.priority,
                evidence_text=item.evidence_text,
            )
            for item in gap.matched_skills
        ],
        missing_required_skills=[
            SkillGapItemResponse(
                skill_name=item.skill_name,
                normalized_name=item.normalized_name,
                requirement_type=item.requirement_type,
                priority=item.priority,
                evidence_text=item.evidence_text,
            )
            for item in gap.missing_required_skills
        ],
        missing_preferred_skills=[
            SkillGapItemResponse(
                skill_name=item.skill_name,
                normalized_name=item.normalized_name,
                requirement_type=item.requirement_type,
                priority=item.priority,
                evidence_text=item.evidence_text,
            )
            for item in gap.missing_preferred_skills
        ],
        match_percentage=gap.match_percentage,
    )
