from __future__ import annotations

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.document_processing.extractor import extract_skills_from_text
from app.ai.document_processing.parser import (
    LocalFileStorage,
    extract_text_from_pdf,
    validate_pdf_upload,
)
from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.models.resume import Resume
from app.models.skill import CandidateSkill
from app.models.user import User
from app.repositories.resume_repository import ResumeRepository
from app.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)


class ResumeService:
    """Handles PDF resume uploads, local disk storage, text parsing, and skill extraction."""

    def __init__(
        self,
        resume_repository: ResumeRepository | None = None,
        user_repository: UserRepository | None = None,
        storage: LocalFileStorage | None = None,
        max_size_bytes: int | None = None,
    ) -> None:
        self.resume_repository = resume_repository or ResumeRepository()
        self.user_repository = user_repository or UserRepository()
        self.storage = storage or LocalFileStorage(settings.storage_root)
        self.max_size_bytes = (
            max_size_bytes if max_size_bytes is not None else settings.max_resume_size_bytes
        )

    async def upload_resume(
        self,
        session: AsyncSession,
        user: User,
        *,
        filename: str | None,
        content_type: str | None,
        data: bytes,
    ) -> tuple[Resume, list[CandidateSkill]]:
        safe_name = validate_pdf_upload(
            filename=filename,
            content_type=content_type,
            data=data,
            max_size_bytes=self.max_size_bytes,
        )

        storage_key = f"resumes/{user.id}/{uuid.uuid4().hex}.pdf"
        self.storage.save_bytes(storage_key, data)

        extracted_text, parse_status = extract_text_from_pdf(data)
        extracted_skills = extract_skills_from_text(extracted_text or "")

        try:
            resume = await self.resume_repository.create(
                session,
                user_id=user.id,
                original_filename=safe_name,
                storage_key=storage_key,
                file_type="application/pdf",
                file_size=len(data),
                extracted_text=extracted_text,
                parse_status=parse_status,
            )

            candidate_skills: list[CandidateSkill] = []
            if extracted_skills:
                profile = user.candidate_profile
                if profile is None:
                    profile = await self.user_repository.create_profile_for_user(
                        session,
                        user=user,
                        full_name=user.email.split("@")[0],
                    )
                candidate_skills = await self.resume_repository.upsert_candidate_skills(
                    session,
                    candidate_profile_id=profile.id,
                    source_resume_id=resume.id,
                    extracted=extracted_skills,
                )

            await session.commit()
        except Exception:
            await session.rollback()
            try:
                self.storage.delete(storage_key)
            except OSError:
                logger.warning("Failed to remove orphaned resume file: %s", storage_key)
            raise

        return resume, candidate_skills

    async def list_resumes(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Resume], int]:
        return await self.resume_repository.list_for_user(
            session,
            user.id,
            limit=limit,
            offset=offset,
        )

    async def get_resume_detail(
        self,
        session: AsyncSession,
        user: User,
        resume_id: uuid.UUID,
    ) -> tuple[Resume, list[CandidateSkill]]:
        resume = await self.resume_repository.get_by_id_for_user(session, resume_id, user.id)
        if resume is None:
            raise NotFoundError("Resume not found.", code="resume_not_found")

        skills: list[CandidateSkill] = []
        if user.candidate_profile is not None:
            skills = await self.resume_repository.list_candidate_skills(
                session,
                user.candidate_profile.id,
                source_resume_id=resume.id,
            )
        return resume, skills

    async def delete_resume(
        self,
        session: AsyncSession,
        user: User,
        resume_id: uuid.UUID,
    ) -> None:
        resume = await self.resume_repository.get_by_id_for_user(session, resume_id, user.id)
        if resume is None:
            raise NotFoundError("Resume not found.", code="resume_not_found")

        storage_key = resume.storage_key
        await self.resume_repository.delete(session, resume)
        await session.commit()

        try:
            self.storage.delete(storage_key)
        except OSError:
            logger.warning("Deleted DB record but failed to delete file: %s", storage_key)

    async def list_my_skills(
        self,
        session: AsyncSession,
        user: User,
    ) -> list[CandidateSkill]:
        if user.candidate_profile is None:
            return []
        return await self.resume_repository.list_candidate_skills(
            session,
            user.candidate_profile.id,
        )
