from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.interview_answer import InterviewAnswer
    from app.models.interview_question import InterviewQuestion
    from app.models.interview_report import InterviewReport
    from app.models.job_description import JobDescription
    from app.models.llm_run import LLMRun
    from app.models.resume import Resume
    from app.models.user import User


class InterviewSession(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "interview_sessions"
    __table_args__ = (
        CheckConstraint("current_question_index >= 0", name="current_question_index_non_negative"),
        CheckConstraint("max_questions >= 1", name="max_questions_positive"),
        Index("ix_interview_sessions_user_id", "user_id"),
        Index("ix_interview_sessions_resume_id", "resume_id"),
        Index("ix_interview_sessions_job_description_id", "job_description_id"),
        Index("ix_interview_sessions_status", "status"),
        Index("ix_interview_sessions_created_at", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    job_description_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_descriptions.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="draft",
        server_default=text("'draft'"),
    )
    current_question_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    max_questions: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
        server_default=text("5"),
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="interview_sessions")
    resume: Mapped[Resume | None] = relationship(back_populates="interview_sessions")
    job_description: Mapped[JobDescription | None] = relationship(
        back_populates="interview_sessions"
    )
    questions: Mapped[list[InterviewQuestion]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="InterviewQuestion.sequence_number",
    )
    answers: Mapped[list[InterviewAnswer]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )
    report: Mapped[InterviewReport | None] = relationship(
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )
    llm_runs: Mapped[list[LLMRun]] = relationship(
        back_populates="session",
        passive_deletes=True,
    )
