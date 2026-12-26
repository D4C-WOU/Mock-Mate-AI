"""Add interview max_questions and internal question rubric columns

Revision ID: 20261226_0002
Revises: 20261226_0001
Create Date: 2026-12-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20261226_0002"
down_revision: str | Sequence[str] | None = "20261226_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interview_sessions",
        sa.Column(
            "max_questions",
            sa.Integer(),
            server_default=sa.text("5"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "max_questions_positive",
        "interview_sessions",
        "max_questions >= 1",
    )

    op.add_column(
        "interview_questions",
        sa.Column(
            "evaluation_criteria",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "interview_questions",
        sa.Column(
            "expected_concepts",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("interview_questions", "expected_concepts")
    op.drop_column("interview_questions", "evaluation_criteria")
    op.drop_constraint(
        "max_questions_positive",
        "interview_sessions",
        type_="check",
    )
    op.drop_column("interview_sessions", "max_questions")
