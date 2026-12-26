from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.document_processing.extractor import ExtractedSkillRequirement
from app.models.job_description import JobDescription, SkillRequirement
from app.models.skill import Skill


class JobDescriptionRepository:
    """Async data-access methods for JobDescription and SkillRequirement records."""

    async def _upsert_skills(
        self,
        session: AsyncSession,
        requirements: list[ExtractedSkillRequirement],
    ) -> dict[str, Skill]:
        if not requirements:
            return {}

        normalized_names = list({req.normalized_name for req in requirements})
        stmt = select(Skill).where(Skill.normalized_name.in_(normalized_names))
        existing_skills = {
            skill.normalized_name: skill
            for skill in (await session.execute(stmt)).scalars().all()
        }

        for req in requirements:
            if req.normalized_name not in existing_skills:
                skill = Skill(
                    name=req.name,
                    normalized_name=req.normalized_name,
                    category=req.category,
                )
                session.add(skill)
                existing_skills[req.normalized_name] = skill

        await session.flush()
        return existing_skills

    async def create_with_requirements(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        title: str,
        company_name: str | None,
        raw_text: str,
        experience_requirement: str | None,
        requirements: list[ExtractedSkillRequirement],
    ) -> JobDescription:
        skills_by_norm = await self._upsert_skills(session, requirements)
        job = JobDescription(
            user_id=user_id,
            title=title,
            company_name=company_name,
            raw_text=raw_text,
            experience_requirement=experience_requirement,
        )
        session.add(job)
        await session.flush()

        for req in requirements:
            skill = skills_by_norm[req.normalized_name]
            session.add(
                SkillRequirement(
                    job_description_id=job.id,
                    skill_id=skill.id,
                    skill_name=req.name,
                    requirement_type=req.requirement_type,
                    priority=req.priority,
                    evidence_text=req.evidence_text,
                )
            )

        await session.flush()
        return await self.get_by_id_for_user(session, job.id, user_id, with_requirements=True)  # type: ignore[return-value]

    async def get_by_id_for_user(
        self,
        session: AsyncSession,
        job_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        with_requirements: bool = False,
    ) -> JobDescription | None:
        stmt = select(JobDescription).where(
            JobDescription.id == job_id,
            JobDescription.user_id == user_id,
        )
        if with_requirements:
            stmt = stmt.options(selectinload(JobDescription.skill_requirements))
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[JobDescription], int]:
        count_stmt = (
            select(func.count())
            .select_from(JobDescription)
            .where(JobDescription.user_id == user_id)
        )
        total = int((await session.execute(count_stmt)).scalar_one())

        stmt = (
            select(JobDescription)
            .where(JobDescription.user_id == user_id)
            .order_by(JobDescription.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await session.execute(stmt)).scalars().all())
        return items, total

    async def update_job(
        self,
        session: AsyncSession,
        job: JobDescription,
        *,
        fields: dict[str, object],
        new_requirements: list[ExtractedSkillRequirement] | None = None,
    ) -> JobDescription:
        for key, value in fields.items():
            setattr(job, key, value)

        if new_requirements is not None:
            job.skill_requirements.clear()
            await session.flush()
            skills_by_norm = await self._upsert_skills(session, new_requirements)
            for req in new_requirements:
                skill = skills_by_norm[req.normalized_name]
                job.skill_requirements.append(
                    SkillRequirement(
                        job_description_id=job.id,
                        skill_id=skill.id,
                        skill_name=req.name,
                        requirement_type=req.requirement_type,
                        priority=req.priority,
                        evidence_text=req.evidence_text,
                    )
                )

        await session.flush()
        return await self.get_by_id_for_user(session, job.id, job.user_id, with_requirements=True)  # type: ignore[return-value]

    async def delete(self, session: AsyncSession, job: JobDescription) -> None:
        await session.delete(job)
        await session.flush()
