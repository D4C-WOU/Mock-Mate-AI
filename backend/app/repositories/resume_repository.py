from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.document_processing.extractor import ExtractedSkill
from app.models.resume import Resume
from app.models.skill import CandidateSkill, Skill


class ResumeRepository:
    """Async data-access methods for Resume, Skill, and CandidateSkill records."""

    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        original_filename: str,
        storage_key: str,
        file_type: str,
        file_size: int,
        extracted_text: str | None,
        parse_status: str,
    ) -> Resume:
        resume = Resume(
            user_id=user_id,
            original_filename=original_filename,
            storage_key=storage_key,
            file_type=file_type,
            file_size=file_size,
            extracted_text=extracted_text,
            parse_status=parse_status,
        )
        session.add(resume)
        await session.flush()
        return resume

    async def get_by_id_for_user(
        self,
        session: AsyncSession,
        resume_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Resume | None:
        stmt = select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Resume], int]:
        count_stmt = select(func.count()).select_from(Resume).where(Resume.user_id == user_id)
        total = int((await session.execute(count_stmt)).scalar_one())

        stmt = (
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.uploaded_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await session.execute(stmt)).scalars().all())
        return items, total

    async def delete(self, session: AsyncSession, resume: Resume) -> None:
        await session.delete(resume)
        await session.flush()

    async def upsert_skills(
        self,
        session: AsyncSession,
        extracted: list[ExtractedSkill],
    ) -> dict[str, Skill]:
        if not extracted:
            return {}

        normalized_names = list({item.normalized_name for item in extracted})
        stmt = select(Skill).where(Skill.normalized_name.in_(normalized_names))
        existing_skills = {
            skill.normalized_name: skill
            for skill in (await session.execute(stmt)).scalars().all()
        }

        for item in extracted:
            if item.normalized_name not in existing_skills:
                skill = Skill(
                    name=item.name,
                    normalized_name=item.normalized_name,
                    category=item.category,
                )
                session.add(skill)
                existing_skills[item.normalized_name] = skill

        await session.flush()
        return existing_skills

    async def upsert_candidate_skills(
        self,
        session: AsyncSession,
        *,
        candidate_profile_id: uuid.UUID,
        source_resume_id: uuid.UUID,
        extracted: list[ExtractedSkill],
    ) -> list[CandidateSkill]:
        if not extracted:
            return []

        skills_by_norm = await self.upsert_skills(session, extracted)
        skill_ids = [skills_by_norm[item.normalized_name].id for item in extracted]

        existing_stmt = (
            select(CandidateSkill)
            .where(
                CandidateSkill.candidate_profile_id == candidate_profile_id,
                CandidateSkill.skill_id.in_(skill_ids),
            )
            .options(selectinload(CandidateSkill.skill))
        )
        existing_map = {
            cs.skill_id: cs for cs in (await session.execute(existing_stmt)).scalars().all()
        }

        saved: list[CandidateSkill] = []
        for item in extracted:
            skill = skills_by_norm[item.normalized_name]
            current = existing_map.get(skill.id)
            if current is None:
                current = CandidateSkill(
                    candidate_profile_id=candidate_profile_id,
                    skill_id=skill.id,
                    skill=skill,
                    evidence_text=item.evidence_text,
                    evidence_status="extracted",
                    source_resume_id=source_resume_id,
                )
                session.add(current)
                existing_map[skill.id] = current
            else:
                current.evidence_text = item.evidence_text
                current.source_resume_id = source_resume_id
                if current.evidence_status == "unverified":
                    current.evidence_status = "extracted"
            saved.append(current)

        await session.flush()
        return saved

    async def list_candidate_skills(
        self,
        session: AsyncSession,
        candidate_profile_id: uuid.UUID,
        *,
        source_resume_id: uuid.UUID | None = None,
    ) -> list[CandidateSkill]:
        stmt = (
            select(CandidateSkill)
            .where(CandidateSkill.candidate_profile_id == candidate_profile_id)
            .options(selectinload(CandidateSkill.skill))
        )
        if source_resume_id is not None:
            stmt = stmt.where(CandidateSkill.source_resume_id == source_resume_id)
        result = await session.execute(stmt)
        return list(result.scalars().all())
