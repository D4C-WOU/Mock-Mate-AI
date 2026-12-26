from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.answer_evaluation import InterviewEvaluation
    from app.models.interview import InterviewSession
    from app.models.interview_question import InterviewQuestion
    from app.models.user import User


class InterviewAnswer(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "interview_answers"
    __table_args__ = (
        UniqueConstraint("question_id", name="uq_interview_answers_question_id"),
        Index("ix_interview_answers_session_id", "session_id"),
        Index("ix_interview_answers_user_id", "user_id"),
        Index("ix_interview_answers_submitted_at", "submitted_at"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interview_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    session: Mapped[InterviewSession] = relationship(back_populates="answers")
    question: Mapped[InterviewQuestion] = relationship(back_populates="answer")
    user: Mapped[User] = relationship(back_populates="interview_answers")
    evaluation: Mapped[InterviewEvaluation | None] = relationship(
        back_populates="answer",
        uselist=False,
        cascade="all, delete-orphan",
    )
