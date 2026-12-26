"""Add ownership and document type to knowledge_documents

Revision ID: 20261226_0003
Revises: 20261226_0002
Create Date: 2026-12-26

Adds:
- knowledge_documents.user_id (nullable FK -> users.id; NULL means a global
  document visible to every user).
- knowledge_documents.document_type (resume | job_description | knowledge).

Existing rows are backfilled with document_type='knowledge' via the server
default. This is a data-preserving, reversible migration.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20261226_0003"
down_revision: str | Sequence[str] | None = "20261226_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "knowledge_documents",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_knowledge_documents_user_id_users",
        "knowledge_documents",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.add_column(
        "knowledge_documents",
        sa.Column(
            "document_type",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'knowledge'"),
        ),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("content", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_knowledge_documents_user_id",
        "knowledge_documents",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_documents_document_type",
        "knowledge_documents",
        ["document_type"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_knowledge_documents_document_type", table_name="knowledge_documents")
    op.drop_index("ix_knowledge_documents_user_id", table_name="knowledge_documents")
    op.drop_constraint(
        "fk_knowledge_documents_user_id_users",
        "knowledge_documents",
        type_="foreignkey",
    )
    op.drop_column("knowledge_documents", "user_id")
    op.drop_column("knowledge_documents", "document_type")
    op.drop_column("knowledge_documents", "content")
