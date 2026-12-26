from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_resume_service
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.resume import (
    CandidateSkillResponse,
    ResumeDetailResponse,
    ResumeListResponse,
    ResumeResponse,
)
from app.services.resume_service import ResumeService

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post(
    "",
    response_model=ResumeDetailResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_413_CONTENT_TOO_LARGE: {"model": ErrorResponse},
        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: {"model": ErrorResponse},
    },
)
async def upload_resume(
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    resume_service: Annotated[ResumeService, Depends(get_resume_service)],
) -> ResumeDetailResponse:
    """Upload a PDF resume, store it outside PostgreSQL, parse text, and extract skills."""
    # Read at most max_size_bytes + 1 so oversized uploads cannot exhaust memory.
    data = await file.read(resume_service.max_size_bytes + 1)
    resume, skills = await resume_service.upload_resume(
        db,
        current_user,
        filename=file.filename,
        content_type=file.content_type,
        data=data,
    )
    return ResumeDetailResponse(
        id=resume.id,
        original_filename=resume.original_filename,
        storage_key=resume.storage_key,
        file_type=resume.file_type,
        file_size=resume.file_size,
        parse_status=resume.parse_status,
        uploaded_at=resume.uploaded_at,
        extracted_text=resume.extracted_text,
        extracted_skills=[CandidateSkillResponse.model_validate(s) for s in skills],
    )


@router.get(
    "",
    response_model=ResumeListResponse,
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def list_resumes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    resume_service: Annotated[ResumeService, Depends(get_resume_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ResumeListResponse:
    """List resumes uploaded by the authenticated user."""
    items, total = await resume_service.list_resumes(db, current_user, limit=limit, offset=offset)
    return ResumeListResponse(
        items=[ResumeResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/skills",
    response_model=list[CandidateSkillResponse],
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def list_my_skills(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    resume_service: Annotated[ResumeService, Depends(get_resume_service)],
) -> list[CandidateSkillResponse]:
    """Return all skills extracted for the authenticated user's candidate profile."""
    skills = await resume_service.list_my_skills(db, current_user)
    return [CandidateSkillResponse.model_validate(s) for s in skills]


@router.get(
    "/{resume_id}",
    response_model=ResumeDetailResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def get_resume(
    resume_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    resume_service: Annotated[ResumeService, Depends(get_resume_service)],
) -> ResumeDetailResponse:
    """Fetch details and extracted skills for one of the authenticated user's resumes."""
    resume, skills = await resume_service.get_resume_detail(db, current_user, resume_id)
    return ResumeDetailResponse(
        id=resume.id,
        original_filename=resume.original_filename,
        storage_key=resume.storage_key,
        file_type=resume.file_type,
        file_size=resume.file_size,
        parse_status=resume.parse_status,
        uploaded_at=resume.uploaded_at,
        extracted_text=resume.extracted_text,
        extracted_skills=[CandidateSkillResponse.model_validate(s) for s in skills],
    )


@router.delete(
    "/{resume_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def delete_resume(
    resume_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    resume_service: Annotated[ResumeService, Depends(get_resume_service)],
) -> Response:
    """Delete an owned resume record and remove its stored file."""
    await resume_service.delete_resume(db, current_user, resume_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
