from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.interview import InterviewSession
    from app.models.interview_answer import InterviewAnswer
    from app.models.skill import Skill


class InterviewQuestion(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "interview_questions"
    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "sequence_number",
            name="uq_interview_questions_session_id_sequence_number",
        ),
        CheckConstraint("sequence_number >= 1", name="sequence_number_positive"),
        Index("ix_interview_questions_skill_id", "skill_id"),
        Index("ix_interview_questions_parent_question_id", "parent_question_id"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="SET NULL"),
        nullable=True,
    )
    difficulty: Mapped[str] = mapped_column(String(50), nullable=False)
    question_type: Mapped[str] = mapped_column(String(50), nullable=False)
    is_follow_up: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    parent_question_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interview_questions.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Internal-only rubric fields used during answer evaluation; never exposed to candidates.
    evaluation_criteria: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    expected_concepts: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    session: Mapped[InterviewSession] = relationship(back_populates="questions")
    skill: Mapped[Skill | None] = relationship(back_populates="interview_questions")
    parent_question: Mapped[InterviewQuestion | None] = relationship(
        remote_side="InterviewQuestion.id",
        back_populates="follow_up_questions",
    )
    follow_up_questions: Mapped[list[InterviewQuestion]] = relationship(
        back_populates="parent_question",
        passive_deletes=True,
    )
    answer: Mapped[InterviewAnswer | None] = relationship(
        back_populates="question",
        uselist=False,
        cascade="all, delete-orphan",
    )
