from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.document_processing.extractor import (
    SkillGapItem,
    SkillGapResult,
    compute_skill_gap,
    extract_job_skill_requirements,
    normalize_skill_name,
)
from app.core.exceptions import NotFoundError
from app.models.job_description import JobDescription
from app.models.user import User
from app.repositories.job_description_repository import JobDescriptionRepository
from app.repositories.resume_repository import ResumeRepository
from app.schemas.job_description import (
    JobDescriptionCreateRequest,
    JobDescriptionUpdateRequest,
)


class JobDescriptionService:
    """Owner-scoped job description management and skill-gap analysis."""

    def __init__(
        self,
        job_repository: JobDescriptionRepository | None = None,
        resume_repository: ResumeRepository | None = None,
    ) -> None:
        self.job_repository = job_repository or JobDescriptionRepository()
        self.resume_repository = resume_repository or ResumeRepository()

    async def create_job_description(
        self,
        session: AsyncSession,
        user: User,
        payload: JobDescriptionCreateRequest,
    ) -> JobDescription:
        requirements = extract_job_skill_requirements(payload.raw_text)
        job = await self.job_repository.create_with_requirements(
            session,
            user_id=user.id,
            title=payload.title,
            company_name=payload.company_name,
            raw_text=payload.raw_text,
            experience_requirement=payload.experience_requirement,
            requirements=requirements,
        )
        await session.commit()
        return job

    async def list_job_descriptions(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[JobDescription], int]:
        return await self.job_repository.list_for_user(
            session,
            user.id,
            limit=limit,
            offset=offset,
        )

    async def get_job_description(
        self,
        session: AsyncSession,
        user: User,
        job_id: uuid.UUID,
    ) -> JobDescription:
        job = await self.job_repository.get_by_id_for_user(
            session,
            job_id,
            user.id,
            with_requirements=True,
        )
        if job is None:
            raise NotFoundError("Job description not found.", code="job_description_not_found")
        return job

    async def update_job_description(
        self,
        session: AsyncSession,
        user: User,
        job_id: uuid.UUID,
        payload: JobDescriptionUpdateRequest,
    ) -> JobDescription:
        job = await self.get_job_description(session, user, job_id)
        updates = payload.model_dump(exclude_unset=True)
        new_requirements = (
            extract_job_skill_requirements(str(updates["raw_text"]))
            if "raw_text" in updates and updates["raw_text"] is not None
            else None
        )
        updated = await self.job_repository.update_job(
            session,
            job,
            fields=updates,
            new_requirements=new_requirements,
        )
        await session.commit()
        return updated

    async def delete_job_description(
        self,
        session: AsyncSession,
        user: User,
        job_id: uuid.UUID,
    ) -> None:
        job = await self.get_job_description(session, user, job_id)
        await self.job_repository.delete(session, job)
        await session.commit()

    async def analyze_skill_gap(
        self,
        session: AsyncSession,
        user: User,
        job_id: uuid.UUID,
    ) -> tuple[SkillGapResult, int, int, int]:
        job = await self.get_job_description(session, user, job_id)

        candidate_skills = (
            await self.resume_repository.list_candidate_skills(session, user.candidate_profile.id)
            if user.candidate_profile is not None
            else []
        )
        candidate_norm_set = {
            normalize_skill_name(cs.skill.normalized_name) for cs in candidate_skills
        }

        req_items = [
            SkillGapItem(
                skill_name=req.skill_name,
                normalized_name=normalize_skill_name(req.skill_name),
                requirement_type=req.requirement_type,
                priority=req.priority,
                evidence_text=req.evidence_text,
            )
            for req in job.skill_requirements
        ]
        # Match aliases cleanly using normalized skill names when linked to canonical Skill.
        required_count = sum(1 for r in req_items if r.requirement_type != "preferred")
        preferred_count = sum(1 for r in req_items if r.requirement_type == "preferred")
        gap = compute_skill_gap(candidate_norm_set, req_items)
        return gap, len(candidate_norm_set), required_count, preferred_count
