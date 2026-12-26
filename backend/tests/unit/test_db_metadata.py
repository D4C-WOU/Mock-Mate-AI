from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID

import app.models  # noqa: F401
from app.core.config import Settings
from app.db.base import Base

BACKEND_DIR = Path(__file__).resolve().parents[2]

EXPECTED_TABLES = {
    "users",
    "candidate_profiles",
    "resumes",
    "skills",
    "candidate_skills",
    "job_descriptions",
    "skill_requirements",
    "interview_sessions",
    "interview_questions",
    "interview_answers",
    "interview_evaluations",
    "interview_reports",
    "knowledge_documents",
    "knowledge_chunks",
    "llm_runs",
}


def test_metadata_contains_exact_15_models() -> None:
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES
    assert len(Base.metadata.tables) == 15


def test_all_tables_have_uuid_primary_keys() -> None:
    for table_name, table in Base.metadata.tables.items():
        pk_cols = list(table.primary_key.columns)
        assert len(pk_cols) == 1, f"{table_name} should have a single primary key column"
        assert pk_cols[0].name == "id"
        assert isinstance(pk_cols[0].type, UUID), f"{table_name}.id should be UUID"
        assert pk_cols[0].type.as_uuid is True


def test_all_timestamp_columns_are_timezone_aware() -> None:
    for table_name, table in Base.metadata.tables.items():
        for col in table.columns:
            if isinstance(col.type, DateTime):
                assert col.type.timezone is True, (
                    f"{table_name}.{col.name} must be timezone-aware"
                )


def test_jsonb_columns_use_postgresql_jsonb() -> None:
    expected_jsonb = {
        "candidate_profiles": {"extracted_data"},
        "interview_evaluations": {
            "strengths",
            "missing_concepts",
            "incorrect_statements",
            "evidence",
        },
        "interview_reports": {
            "topic_performance",
            "strengths",
            "weak_areas",
            "missed_concepts",
            "study_plan",
        },
        "knowledge_chunks": {"metadata"},
    }
    for table_name, col_names in expected_jsonb.items():
        table = Base.metadata.tables[table_name]
        for col_name in col_names:
            assert col_name in table.c, f"Missing {table_name}.{col_name}"
            assert isinstance(table.c[col_name].type, JSONB)


def test_knowledge_chunk_embedding_is_unconstrained_vector() -> None:
    table = Base.metadata.tables["knowledge_chunks"]
    embedding_col = table.c["embedding"]
    assert isinstance(embedding_col.type, Vector)
    assert embedding_col.type.dim is None
    assert embedding_col.nullable is True
    # Ensure no premature vector index is defined while dimension is unconfirmed.
    assert not any("embedding" in [col.name for col in idx.columns] for idx in table.indexes)


def test_knowledge_chunk_metadata_column_mapping() -> None:
    from app.models.knowledge import KnowledgeChunk

    assert "metadata" in Base.metadata.tables["knowledge_chunks"].c
    assert KnowledgeChunk.__table__.c["metadata"].key == "metadata"
    assert hasattr(KnowledgeChunk, "chunk_metadata")


def test_required_unique_constraints_exist() -> None:
    expected_uniques = {
        "users": {("email",)},
        "candidate_profiles": {("user_id",)},
        "skills": {("normalized_name",)},
        "candidate_skills": {("candidate_profile_id", "skill_id")},
        "interview_questions": {("session_id", "sequence_number")},
        "interview_answers": {("question_id",)},
        "interview_evaluations": {("answer_id",)},
        "interview_reports": {("session_id",)},
        "knowledge_chunks": {("document_id", "chunk_index")},
    }
    for table_name, expected_sets in expected_uniques.items():
        table = Base.metadata.tables[table_name]
        actual_sets = {
            tuple(col.name for col in constraint.columns)
            for constraint in table.constraints
            if isinstance(constraint, UniqueConstraint)
        }
        for cols in expected_sets:
            assert cols in actual_sets, f"Missing unique constraint {cols} on {table_name}"


def test_no_redundant_single_column_indexes_on_unique_leading_columns() -> None:
    for table_name, table in Base.metadata.tables.items():
        unique_leading_cols = {
            next(iter(constraint.columns)).name
            for constraint in table.constraints
            if isinstance(constraint, UniqueConstraint) and len(constraint.columns) >= 1
        }
        for idx in table.indexes:
            idx_cols = [col.name for col in idx.columns]
            if len(idx_cols) == 1:
                assert idx_cols[0] not in unique_leading_cols, (
                    f"Redundant index {idx.name} on {table_name}.{idx_cols[0]}"
                )


def test_evaluation_score_check_constraints_present() -> None:
    table = Base.metadata.tables["interview_evaluations"]
    score_cols = {
        "correctness_score",
        "conceptual_understanding_score",
        "completeness_score",
        "depth_score",
        "communication_score",
        "overall_score",
    }
    check_sqls = {c.name: str(c.sqltext) for c in table.constraints if hasattr(c, "sqltext")}
    for col in score_cols:
        assert any(
            col in sql and ">= 0" in sql and "<= 100" in sql for sql in check_sqls.values()
        ), f"Missing 0..100 CHECK constraint for {col}"


def test_database_url_has_no_hardcoded_password() -> None:
    cfg = Settings(_env_file=None, database_url=None)
    with pytest.raises(RuntimeError, match="DATABASE_URL is not configured"):
        cfg.get_database_url()


def test_alembic_offline_sql_generation() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Alembic offline SQL failed:\n{result.stderr}"
    sql = result.stdout
    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql
    for table_name in EXPECTED_TABLES:
        assert f"CREATE TABLE {table_name} (" in sql, f"Missing CREATE TABLE for {table_name}"
    assert "embedding VECTOR" in sql
    assert "CONSTRAINT ck_resumes_file_size_non_negative " in sql
    assert "CONSTRAINT ck_interview_evaluations_overall_score_range " in sql
    assert "_ck_" not in sql
    assert "_uq_" not in sql
    assert "_fk_" not in sql
