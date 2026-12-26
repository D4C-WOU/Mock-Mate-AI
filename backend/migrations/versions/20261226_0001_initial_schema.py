"""Initial PostgreSQL schema for MockMate 2.0

Revision ID: 20261226_0001
Revises:
Create Date: 2026-12-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20261226_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Ensure pgvector extension is enabled before creating vector columns.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_created_at", "users", ["created_at"], unique=False)

    op.create_table(
        "skills",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("normalized_name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_skills"),
        sa.UniqueConstraint("normalized_name", name="uq_skills_normalized_name"),
    )

    op.create_table(
        "knowledge_documents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("source", sa.String(length=512), nullable=False),
        sa.Column("content_hash", sa.String(length=128), nullable=False),
        sa.Column(
            "status",
            sa.String(length=50),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_documents"),
    )
    op.create_index(
        "ix_knowledge_documents_content_hash",
        "knowledge_documents",
        ["content_hash"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_documents_created_at",
        "knowledge_documents",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_documents_status",
        "knowledge_documents",
        ["status"],
        unique=False,
    )

    op.create_table(
        "candidate_profiles",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("experience_level", sa.String(length=64), nullable=True),
        sa.Column("professional_summary", sa.Text(), nullable=True),
        sa.Column(
            "extracted_data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_candidate_profiles_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_candidate_profiles"),
        sa.UniqueConstraint("user_id", name="uq_candidate_profiles_user_id"),
    )

    op.create_table(
        "resumes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("file_type", sa.String(length=100), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column(
            "parse_status",
            sa.String(length=32),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("file_size >= 0", name="file_size_non_negative"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_resumes_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_resumes"),
    )
    op.create_index("ix_resumes_uploaded_at", "resumes", ["uploaded_at"], unique=False)
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"], unique=False)

    op.create_table(
        "job_descriptions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("experience_requirement", sa.String(length=120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_job_descriptions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_descriptions"),
    )
    op.create_index(
        "ix_job_descriptions_created_at",
        "job_descriptions",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_job_descriptions_user_id",
        "job_descriptions",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "knowledge_chunks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        # Unconstrained vector dimension until embedding model is finalized; no vector index yet.
        sa.Column("embedding", Vector(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "chunk_index >= 0",
            name="chunk_index_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="fk_knowledge_chunks_document_id_knowledge_documents",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_chunks"),
        sa.UniqueConstraint(
            "document_id",
            "chunk_index",
            name="uq_knowledge_chunks_document_id_chunk_index",
        ),
    )

    op.create_table(
        "candidate_skills",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("candidate_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=True),
        sa.Column("proficiency_estimate", sa.String(length=50), nullable=True),
        sa.Column(
            "evidence_status",
            sa.String(length=50),
            server_default=sa.text("'unverified'"),
            nullable=False,
        ),
        sa.Column("source_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["candidate_profile_id"],
            ["candidate_profiles.id"],
            name="fk_candidate_skills_candidate_profile_id_candidate_profiles",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name="fk_candidate_skills_skill_id_skills",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_resume_id"],
            ["resumes.id"],
            name="fk_candidate_skills_source_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_candidate_skills"),
        sa.UniqueConstraint(
            "candidate_profile_id",
            "skill_id",
            name="uq_candidate_skills_candidate_profile_id_skill_id",
        ),
    )
    op.create_index("ix_candidate_skills_skill_id", "candidate_skills", ["skill_id"], unique=False)
    op.create_index(
        "ix_candidate_skills_source_resume_id",
        "candidate_skills",
        ["source_resume_id"],
        unique=False,
    )

    op.create_table(
        "skill_requirements",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("job_description_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("skill_name", sa.String(length=120), nullable=False),
        sa.Column(
            "requirement_type",
            sa.String(length=50),
            server_default=sa.text("'required'"),
            nullable=False,
        ),
        sa.Column(
            "priority",
            sa.String(length=32),
            server_default=sa.text("'medium'"),
            nullable=False,
        ),
        sa.Column("evidence_text", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["job_description_id"],
            ["job_descriptions.id"],
            name="fk_skill_requirements_job_description_id_job_descriptions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name="fk_skill_requirements_skill_id_skills",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_skill_requirements"),
    )
    op.create_index(
        "ix_skill_requirements_job_description_id",
        "skill_requirements",
        ["job_description_id"],
        unique=False,
    )
    op.create_index(
        "ix_skill_requirements_skill_id",
        "skill_requirements",
        ["skill_id"],
        unique=False,
    )

    op.create_table(
        "interview_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("job_description_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("difficulty", sa.String(length=50), nullable=False),
        sa.Column(
            "status",
            sa.String(length=50),
            server_default=sa.text("'draft'"),
            nullable=False,
        ),
        sa.Column(
            "current_question_index",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "current_question_index >= 0",
            name="current_question_index_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["job_description_id"],
            ["job_descriptions.id"],
            name="fk_interview_sessions_job_description_id_job_descriptions",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name="fk_interview_sessions_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_interview_sessions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_interview_sessions"),
    )
    op.create_index(
        "ix_interview_sessions_created_at",
        "interview_sessions",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_interview_sessions_job_description_id",
        "interview_sessions",
        ["job_description_id"],
        unique=False,
    )
    op.create_index(
        "ix_interview_sessions_resume_id",
        "interview_sessions",
        ["resume_id"],
        unique=False,
    )
    op.create_index(
        "ix_interview_sessions_status",
        "interview_sessions",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_interview_sessions_user_id",
        "interview_sessions",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "interview_questions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("topic", sa.String(length=120), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("difficulty", sa.String(length=50), nullable=False),
        sa.Column("question_type", sa.String(length=50), nullable=False),
        sa.Column(
            "is_follow_up",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("parent_question_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.CheckConstraint(
            "sequence_number >= 1",
            name="sequence_number_positive",
        ),
        sa.ForeignKeyConstraint(
            ["parent_question_id"],
            ["interview_questions.id"],
            name="fk_interview_questions_parent_question_id_interview_questions",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["interview_sessions.id"],
            name="fk_interview_questions_session_id_interview_sessions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name="fk_interview_questions_skill_id_skills",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_interview_questions"),
        sa.UniqueConstraint(
            "session_id",
            "sequence_number",
            name="uq_interview_questions_session_id_sequence_number",
        ),
    )
    op.create_index(
        "ix_interview_questions_parent_question_id",
        "interview_questions",
        ["parent_question_id"],
        unique=False,
    )
    op.create_index(
        "ix_interview_questions_skill_id",
        "interview_questions",
        ["skill_id"],
        unique=False,
    )

    op.create_table(
        "interview_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("overall_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column(
            "topic_performance",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "strengths",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "weak_areas",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "missed_concepts",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "study_plan",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="overall_score_range",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["interview_sessions.id"],
            name="fk_interview_reports_session_id_interview_sessions",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_interview_reports"),
        sa.UniqueConstraint("session_id", name="uq_interview_reports_session_id"),
    )
    op.create_index(
        "ix_interview_reports_generated_at",
        "interview_reports",
        ["generated_at"],
        unique=False,
    )

    op.create_table(
        "llm_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("operation", sa.String(length=100), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column(
            "success",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("error_type", sa.String(length=120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "estimated_cost IS NULL OR estimated_cost >= 0",
            name="estimated_cost_non_negative",
        ),
        sa.CheckConstraint(
            "input_tokens IS NULL OR input_tokens >= 0",
            name="input_tokens_non_negative",
        ),
        sa.CheckConstraint(
            "latency_ms IS NULL OR latency_ms >= 0",
            name="latency_ms_non_negative",
        ),
        sa.CheckConstraint(
            "output_tokens IS NULL OR output_tokens >= 0",
            name="output_tokens_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["interview_sessions.id"],
            name="fk_llm_runs_session_id_interview_sessions",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_llm_runs_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_llm_runs"),
    )
    op.create_index("ix_llm_runs_created_at", "llm_runs", ["created_at"], unique=False)
    op.create_index("ix_llm_runs_operation", "llm_runs", ["operation"], unique=False)
    op.create_index("ix_llm_runs_session_id", "llm_runs", ["session_id"], unique=False)
    op.create_index("ix_llm_runs_user_id", "llm_runs", ["user_id"], unique=False)

    op.create_table(
        "interview_answers",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["interview_questions.id"],
            name="fk_interview_answers_question_id_interview_questions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["interview_sessions.id"],
            name="fk_interview_answers_session_id_interview_sessions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_interview_answers_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_interview_answers"),
        sa.UniqueConstraint("question_id", name="uq_interview_answers_question_id"),
    )
    op.create_index(
        "ix_interview_answers_session_id",
        "interview_answers",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        "ix_interview_answers_submitted_at",
        "interview_answers",
        ["submitted_at"],
        unique=False,
    )
    op.create_index(
        "ix_interview_answers_user_id",
        "interview_answers",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "interview_evaluations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("answer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("correctness_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column(
            "conceptual_understanding_score",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
        ),
        sa.Column("completeness_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("depth_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("communication_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("overall_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column(
            "strengths",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "missing_concepts",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "incorrect_statements",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("ideal_answer", sa.Text(), nullable=True),
        sa.Column(
            "follow_up_recommended",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "communication_score >= 0 AND communication_score <= 100",
            name="communication_score_range",
        ),
        sa.CheckConstraint(
            "completeness_score >= 0 AND completeness_score <= 100",
            name="completeness_score_range",
        ),
        sa.CheckConstraint(
            "conceptual_understanding_score >= 0 AND conceptual_understanding_score <= 100",
            name="conceptual_understanding_score_range",
        ),
        sa.CheckConstraint(
            "correctness_score >= 0 AND correctness_score <= 100",
            name="correctness_score_range",
        ),
        sa.CheckConstraint(
            "depth_score >= 0 AND depth_score <= 100",
            name="depth_score_range",
        ),
        sa.CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="overall_score_range",
        ),
        sa.ForeignKeyConstraint(
            ["answer_id"],
            ["interview_answers.id"],
            name="fk_interview_evaluations_answer_id_interview_answers",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_interview_evaluations"),
        sa.UniqueConstraint("answer_id", name="uq_interview_evaluations_answer_id"),
    )
    op.create_index(
        "ix_interview_evaluations_created_at",
        "interview_evaluations",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_interview_evaluations_created_at", table_name="interview_evaluations")
    op.drop_table("interview_evaluations")

    op.drop_index("ix_interview_answers_user_id", table_name="interview_answers")
    op.drop_index("ix_interview_answers_submitted_at", table_name="interview_answers")
    op.drop_index("ix_interview_answers_session_id", table_name="interview_answers")
    op.drop_table("interview_answers")

    op.drop_index("ix_llm_runs_user_id", table_name="llm_runs")
    op.drop_index("ix_llm_runs_session_id", table_name="llm_runs")
    op.drop_index("ix_llm_runs_operation", table_name="llm_runs")
    op.drop_index("ix_llm_runs_created_at", table_name="llm_runs")
    op.drop_table("llm_runs")

    op.drop_index("ix_interview_reports_generated_at", table_name="interview_reports")
    op.drop_table("interview_reports")

    op.drop_index("ix_interview_questions_skill_id", table_name="interview_questions")
    op.drop_index(
        "ix_interview_questions_parent_question_id",
        table_name="interview_questions",
    )
    op.drop_table("interview_questions")

    op.drop_index("ix_interview_sessions_user_id", table_name="interview_sessions")
    op.drop_index("ix_interview_sessions_status", table_name="interview_sessions")
    op.drop_index("ix_interview_sessions_resume_id", table_name="interview_sessions")
    op.drop_index(
        "ix_interview_sessions_job_description_id",
        table_name="interview_sessions",
    )
    op.drop_index("ix_interview_sessions_created_at", table_name="interview_sessions")
    op.drop_table("interview_sessions")

    op.drop_index("ix_skill_requirements_skill_id", table_name="skill_requirements")
    op.drop_index(
        "ix_skill_requirements_job_description_id",
        table_name="skill_requirements",
    )
    op.drop_table("skill_requirements")

    op.drop_index("ix_candidate_skills_source_resume_id", table_name="candidate_skills")
    op.drop_index("ix_candidate_skills_skill_id", table_name="candidate_skills")
    op.drop_table("candidate_skills")

    op.drop_table("knowledge_chunks")

    op.drop_index("ix_job_descriptions_user_id", table_name="job_descriptions")
    op.drop_index("ix_job_descriptions_created_at", table_name="job_descriptions")
    op.drop_table("job_descriptions")

    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_index("ix_resumes_uploaded_at", table_name="resumes")
    op.drop_table("resumes")

    op.drop_table("candidate_profiles")

    op.drop_index("ix_knowledge_documents_status", table_name="knowledge_documents")
    op.drop_index("ix_knowledge_documents_created_at", table_name="knowledge_documents")
    op.drop_index("ix_knowledge_documents_content_hash", table_name="knowledge_documents")
    op.drop_table("knowledge_documents")

    op.drop_table("skills")

    op.drop_index("ix_users_created_at", table_name="users")
    op.drop_table("users")
    # The vector extension is intentionally not dropped on downgrade.
