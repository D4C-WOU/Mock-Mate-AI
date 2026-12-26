from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.interview_answer import InterviewAnswer


class InterviewEvaluation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "interview_evaluations"
    __table_args__ = (
        UniqueConstraint("answer_id", name="uq_interview_evaluations_answer_id"),
        CheckConstraint(
            "correctness_score >= 0 AND correctness_score <= 100",
            name="correctness_score_range",
        ),
        CheckConstraint(
            "conceptual_understanding_score >= 0 AND conceptual_understanding_score <= 100",
            name="conceptual_understanding_score_range",
        ),
        CheckConstraint(
            "completeness_score >= 0 AND completeness_score <= 100",
            name="completeness_score_range",
        ),
        CheckConstraint(
            "depth_score >= 0 AND depth_score <= 100",
            name="depth_score_range",
        ),
        CheckConstraint(
            "communication_score >= 0 AND communication_score <= 100",
            name="communication_score_range",
        ),
        CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="overall_score_range",
        ),
        Index("ix_interview_evaluations_created_at", "created_at"),
    )

    answer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interview_answers.id", ondelete="CASCADE"),
        nullable=False,
    )
    correctness_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    conceptual_understanding_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    completeness_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    depth_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    communication_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    overall_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    strengths: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    missing_concepts: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    incorrect_statements: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    evidence: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    ideal_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_recommended: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    answer: Mapped[InterviewAnswer] = relationship(back_populates="evaluation")
