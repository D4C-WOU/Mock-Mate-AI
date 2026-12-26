from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.interview import InterviewSession
    from app.models.skill import Skill
    from app.models.user import User


class JobDescription(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "job_descriptions"
    __table_args__ = (
        Index("ix_job_descriptions_user_id", "user_id"),
        Index("ix_job_descriptions_created_at", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    experience_requirement: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="job_descriptions")
    skill_requirements: Mapped[list[SkillRequirement]] = relationship(
        back_populates="job_description",
        cascade="all, delete-orphan",
    )
    interview_sessions: Mapped[list[InterviewSession]] = relationship(
        back_populates="job_description",
        passive_deletes=True,
    )


class SkillRequirement(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "skill_requirements"
    __table_args__ = (
        Index("ix_skill_requirements_job_description_id", "job_description_id"),
        Index("ix_skill_requirements_skill_id", "skill_id"),
    )

    job_description_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_descriptions.id", ondelete="CASCADE"),
        nullable=False,
    )
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="SET NULL"),
        nullable=True,
    )
    skill_name: Mapped[str] = mapped_column(String(120), nullable=False)
    requirement_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="required",
        server_default=text("'required'"),
    )
    priority: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="medium",
        server_default=text("'medium'"),
    )
    evidence_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    job_description: Mapped[JobDescription] = relationship(back_populates="skill_requirements")
    skill: Mapped[Skill | None] = relationship(back_populates="skill_requirements")
