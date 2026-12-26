from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.candidate_profile import CandidateProfile
    from app.models.interview_question import InterviewQuestion
    from app.models.job_description import SkillRequirement
    from app.models.resume import Resume


class Skill(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("normalized_name", name="uq_skills_normalized_name"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)

    candidate_skills: Mapped[list[CandidateSkill]] = relationship(back_populates="skill")
    skill_requirements: Mapped[list[SkillRequirement]] = relationship(
        back_populates="skill",
        passive_deletes=True,
    )
    interview_questions: Mapped[list[InterviewQuestion]] = relationship(
        back_populates="skill",
        passive_deletes=True,
    )


class CandidateSkill(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "candidate_skills"
    __table_args__ = (
        UniqueConstraint(
            "candidate_profile_id",
            "skill_id",
            name="uq_candidate_skills_candidate_profile_id_skill_id",
        ),
        Index("ix_candidate_skills_skill_id", "skill_id"),
        Index("ix_candidate_skills_source_resume_id", "source_resume_id"),
    )

    candidate_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="RESTRICT"),
        nullable=False,
    )
    evidence_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    proficiency_estimate: Mapped[str | None] = mapped_column(String(50), nullable=True)
    evidence_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="unverified",
        server_default=text("'unverified'"),
    )
    source_resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )

    candidate_profile: Mapped[CandidateProfile] = relationship(back_populates="candidate_skills")
    skill: Mapped[Skill] = relationship(back_populates="candidate_skills")
    source_resume: Mapped[Resume | None] = relationship(back_populates="candidate_skills")
