from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.orm import selectinload

from app.db.init_db import check_database_connection, check_pgvector_extension
from app.models import (
    CandidateProfile,
    CandidateSkill,
    InterviewAnswer,
    InterviewEvaluation,
    InterviewQuestion,
    InterviewReport,
    InterviewSession,
    JobDescription,
    KnowledgeChunk,
    KnowledgeDocument,
    LLMRun,
    Resume,
    Skill,
    SkillRequirement,
    User,
)


async def _create_user(session: AsyncSession, email: str = "alice@example.com") -> User:
    user = User(email=email, password_hash="hashed-password-placeholder")
    session.add(user)
    await session.flush()
    return user


async def _create_session_with_question(
    session: AsyncSession,
    user: User,
    *,
    sequence_number: int = 1,
) -> tuple[InterviewSession, InterviewQuestion]:
    interview_session = InterviewSession(
        user_id=user.id,
        title="Backend Technical Interview",
        category="backend",
        difficulty="junior",
        status="in_progress",
    )
    session.add(interview_session)
    await session.flush()

    question = InterviewQuestion(
        session_id=interview_session.id,
        sequence_number=sequence_number,
        question_text="What is the difference between a process and a thread?",
        topic="operating_systems",
        difficulty="junior",
        question_type="conceptual",
        is_follow_up=False,
    )
    session.add(question)
    await session.flush()
    return interview_session, question


async def _create_answer(
    session: AsyncSession,
    user: User,
    interview_session: InterviewSession,
    question: InterviewQuestion,
    answer_text: str = "Processes have isolated memory while threads share address space.",
) -> InterviewAnswer:
    answer = InterviewAnswer(
        session_id=interview_session.id,
        question_id=question.id,
        user_id=user.id,
        answer_text=answer_text,
    )
    session.add(answer)
    await session.flush()
    return answer


async def test_database_connection_and_pgvector(db_engine: AsyncEngine) -> None:
    await check_database_connection(db_engine)
    assert await check_pgvector_extension(db_engine) is True

    async with db_engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename = 'users'"
            )
        )
        assert result.scalar_one_or_none() == "users"


async def test_user_creation(db_session: AsyncSession) -> None:
    user = await _create_user(db_session, email="student@example.com")
    assert user.id is not None
    assert user.is_active is True
    assert user.created_at is not None
    assert user.created_at.tzinfo is not None
    assert user.updated_at is not None
    assert user.updated_at.tzinfo is not None

    fetched = (
        await db_session.execute(select(User).where(User.email == "student@example.com"))
    ).scalar_one()
    assert fetched.id == user.id


async def test_unique_email_constraint(db_session: AsyncSession) -> None:
    await _create_user(db_session, email="duplicate@example.com")

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            await _create_user(db_session, email="duplicate@example.com")


async def test_full_foreign_key_relationships(db_session: AsyncSession) -> None:
    user = await _create_user(db_session, email="candidate@example.com")

    profile = CandidateProfile(
        user_id=user.id,
        full_name="Ada Lovelace",
        experience_level="fresh_graduate",
        professional_summary="Aspiring backend engineer.",
        extracted_data={"education": ["BSc CS"]},
    )
    resume = Resume(
        user_id=user.id,
        original_filename="ada_resume.pdf",
        storage_key="resumes/user-1/ada_resume.pdf",
        file_type="application/pdf",
        file_size=102400,
        extracted_text="Python, FastAPI, PostgreSQL",
        parse_status="completed",
    )
    skill = Skill(name="PostgreSQL", normalized_name="postgresql", category="database")
    job = JobDescription(
        user_id=user.id,
        title="Junior Backend Engineer",
        company_name="Acme Corp",
        raw_text="Looking for Python and PostgreSQL fundamentals.",
        experience_requirement="0-2 years",
    )
    db_session.add_all([profile, resume, skill, job])
    await db_session.flush()

    candidate_skill = CandidateSkill(
        candidate_profile_id=profile.id,
        skill_id=skill.id,
        evidence_text="Built API backed by PostgreSQL",
        proficiency_estimate="intermediate",
        evidence_status="verified",
        source_resume_id=resume.id,
    )
    requirement = SkillRequirement(
        job_description_id=job.id,
        skill_id=skill.id,
        skill_name="PostgreSQL",
        requirement_type="required",
        priority="high",
        evidence_text="Must know indexing and transactions.",
    )
    interview_session = InterviewSession(
        user_id=user.id,
        resume_id=resume.id,
        job_description_id=job.id,
        title="PostgreSQL Deep Dive",
        category="database",
        difficulty="junior",
        status="completed",
    )
    db_session.add_all([candidate_skill, requirement, interview_session])
    await db_session.flush()

    q1 = InterviewQuestion(
        session_id=interview_session.id,
        sequence_number=1,
        question_text="What is a B-tree index?",
        topic="indexing",
        skill_id=skill.id,
        difficulty="junior",
        question_type="conceptual",
        is_follow_up=False,
    )
    db_session.add(q1)
    await db_session.flush()

    q2 = InterviewQuestion(
        session_id=interview_session.id,
        sequence_number=2,
        question_text="When might Postgres skip an index scan?",
        topic="indexing",
        skill_id=skill.id,
        difficulty="junior",
        question_type="follow_up",
        is_follow_up=True,
        parent_question_id=q1.id,
    )
    db_session.add(q2)
    await db_session.flush()

    answer = await _create_answer(db_session, user, interview_session, q1)
    evaluation = InterviewEvaluation(
        answer_id=answer.id,
        correctness_score=Decimal("85.00"),
        conceptual_understanding_score=Decimal("80.00"),
        completeness_score=Decimal("75.00"),
        depth_score=Decimal("70.00"),
        communication_score=Decimal("90.00"),
        overall_score=Decimal("80.00"),
        strengths=["Clear explanation"],
        missing_concepts=["Write amplification"],
        incorrect_statements=[],
        evidence=["Correctly described balanced tree lookup"],
        ideal_answer="A B-tree index keeps keys sorted for O(log n) lookups and range scans.",
        follow_up_recommended=True,
        model_name="test-model",
    )
    report = InterviewReport(
        session_id=interview_session.id,
        overall_score=Decimal("80.00"),
        topic_performance={"indexing": 80},
        strengths=["Good clarity"],
        weak_areas=["Query planner internals"],
        missed_concepts=["Write amplification"],
        study_plan=[{"topic": "EXPLAIN ANALYZE", "priority": "high"}],
    )
    llm_run = LLMRun(
        user_id=user.id,
        session_id=interview_session.id,
        operation="evaluate_answer",
        provider="gemini",
        model="gemini-test",
        latency_ms=420,
        input_tokens=500,
        output_tokens=180,
        estimated_cost=Decimal("0.000450"),
        success=True,
    )
    db_session.add_all([evaluation, report, llm_run])
    await db_session.flush()

    loaded_session = (
        await db_session.execute(
            select(InterviewSession)
            .where(InterviewSession.id == interview_session.id)
            .options(
                selectinload(InterviewSession.questions).selectinload(
                    InterviewQuestion.follow_up_questions
                ),
                selectinload(InterviewSession.answers).selectinload(
                    InterviewAnswer.evaluation
                ),
                selectinload(InterviewSession.report),
                selectinload(InterviewSession.llm_runs),
            )
        )
    ).scalar_one()

    assert loaded_session.resume_id == resume.id
    assert loaded_session.job_description_id == job.id
    assert len(loaded_session.questions) == 2
    assert loaded_session.questions[0].follow_up_questions[0].id == q2.id
    assert loaded_session.answers[0].evaluation is not None
    assert loaded_session.answers[0].evaluation.overall_score == Decimal("80.00")
    assert loaded_session.report is not None
    assert loaded_session.report.overall_score == Decimal("80.00")
    assert len(loaded_session.llm_runs) == 1


async def test_unique_candidate_skill_constraint(db_session: AsyncSession) -> None:
    user = await _create_user(db_session, email="skills@example.com")
    profile = CandidateProfile(user_id=user.id, full_name="Grace Hopper")
    skill = Skill(name="Python", normalized_name="python", category="language")
    db_session.add_all([profile, skill])
    await db_session.flush()

    db_session.add(
        CandidateSkill(
            candidate_profile_id=profile.id,
            skill_id=skill.id,
            evidence_status="verified",
        )
    )
    await db_session.flush()

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                CandidateSkill(
                    candidate_profile_id=profile.id,
                    skill_id=skill.id,
                    evidence_status="claimed",
                )
            )
            await db_session.flush()


async def test_unique_interview_question_sequence(db_session: AsyncSession) -> None:
    user = await _create_user(db_session, email="seq@example.com")
    interview_session, _ = await _create_session_with_question(db_session, user, sequence_number=1)

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                InterviewQuestion(
                    session_id=interview_session.id,
                    sequence_number=1,
                    question_text="Duplicate sequence question?",
                    topic="os",
                    difficulty="junior",
                    question_type="conceptual",
                )
            )
            await db_session.flush()


async def test_one_answer_per_question(db_session: AsyncSession) -> None:
    user = await _create_user(db_session, email="ans@example.com")
    interview_session, question = await _create_session_with_question(db_session, user)
    await _create_answer(db_session, user, interview_session, question)

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            await _create_answer(
                db_session,
                user,
                interview_session,
                question,
                answer_text="Second answer for the same question.",
            )


@pytest.mark.parametrize(
    "score_field",
    [
        "correctness_score",
        "conceptual_understanding_score",
        "completeness_score",
        "depth_score",
        "communication_score",
        "overall_score",
    ],
)
@pytest.mark.parametrize("bad_score", [Decimal("-0.01"), Decimal("100.01")])
async def test_evaluation_score_range_constraints(
    db_session: AsyncSession,
    score_field: str,
    bad_score: Decimal,
) -> None:
    user = await _create_user(db_session, email=f"score-{score_field}-{bad_score}@example.com")
    interview_session, question = await _create_session_with_question(db_session, user)
    answer = await _create_answer(db_session, user, interview_session, question)

    payload = {
        "answer_id": answer.id,
        "correctness_score": Decimal("50.00"),
        "conceptual_understanding_score": Decimal("50.00"),
        "completeness_score": Decimal("50.00"),
        "depth_score": Decimal("50.00"),
        "communication_score": Decimal("50.00"),
        "overall_score": Decimal("50.00"),
        "model_name": "test-model",
    }
    payload[score_field] = bad_score

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(InterviewEvaluation(**payload))
            await db_session.flush()


async def test_evaluation_score_boundary_values_allowed(db_session: AsyncSession) -> None:
    user = await _create_user(db_session, email="bounds@example.com")
    interview_session, q1 = await _create_session_with_question(db_session, user, sequence_number=1)
    q2 = InterviewQuestion(
        session_id=interview_session.id,
        sequence_number=2,
        question_text="Second question?",
        topic="os",
        difficulty="junior",
        question_type="conceptual",
    )
    db_session.add(q2)
    await db_session.flush()

    a1 = await _create_answer(db_session, user, interview_session, q1)
    a2 = await _create_answer(db_session, user, interview_session, q2)

    db_session.add_all(
        [
            InterviewEvaluation(
                answer_id=a1.id,
                correctness_score=Decimal("0.00"),
                conceptual_understanding_score=Decimal("0.00"),
                completeness_score=Decimal("0.00"),
                depth_score=Decimal("0.00"),
                communication_score=Decimal("0.00"),
                overall_score=Decimal("0.00"),
                model_name="test-model",
            ),
            InterviewEvaluation(
                answer_id=a2.id,
                correctness_score=Decimal("100.00"),
                conceptual_understanding_score=Decimal("100.00"),
                completeness_score=Decimal("100.00"),
                depth_score=Decimal("100.00"),
                communication_score=Decimal("100.00"),
                overall_score=Decimal("100.00"),
                model_name="test-model",
            ),
        ]
    )
    await db_session.flush()


async def test_knowledge_chunk_relationships_and_constraints(db_session: AsyncSession) -> None:
    doc = KnowledgeDocument(
        title="PostgreSQL Indexing Guide",
        source="internal/docs/pg-indexing.md",
        content_hash="sha256-abc123",
        status="indexed",
    )
    db_session.add(doc)
    await db_session.flush()

    chunk_0 = KnowledgeChunk(
        document_id=doc.id,
        chunk_index=0,
        content="B-tree indexes support equality and range queries.",
        embedding=[0.1, 0.2, 0.3],
        chunk_metadata={"section": "b-tree"},
    )
    chunk_1 = KnowledgeChunk(
        document_id=doc.id,
        chunk_index=1,
        content="GIN indexes are useful for JSONB containment queries.",
        embedding=None,
        chunk_metadata={"section": "gin"},
    )
    db_session.add_all([chunk_0, chunk_1])
    await db_session.flush()

    loaded_doc = (
        await db_session.execute(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.id == doc.id)
            .options(selectinload(KnowledgeDocument.chunks))
        )
    ).scalar_one()
    assert [c.chunk_index for c in loaded_doc.chunks] == [0, 1]
    assert list(loaded_doc.chunks[0].embedding) == pytest.approx([0.1, 0.2, 0.3])
    assert loaded_doc.chunks[0].chunk_metadata == {"section": "b-tree"}
    assert loaded_doc.chunks[1].embedding is None

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                KnowledgeChunk(
                    document_id=doc.id,
                    chunk_index=0,
                    content="Duplicate chunk index.",
                )
            )
            await db_session.flush()
