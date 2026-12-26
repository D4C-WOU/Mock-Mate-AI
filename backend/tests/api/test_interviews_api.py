from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.ai.document_processing.parser import LocalFileStorage
from app.ai.evaluation.rubric import AnswerEvaluationOutput, GeneratedQuestionOutput
from app.api.dependencies import (
    get_auth_service,
    get_evaluation_service,
    get_interview_service,
    get_job_description_service,
    get_resume_service,
)
from app.db.session import get_db
from app.main import app
from app.services.auth_service import AuthService
from app.services.evaluation_service import EvaluationService
from app.services.interview_service import InterviewService
from app.services.job_description_service import JobDescriptionService
from app.services.resume_service import ResumeService
from tests.api.test_auth_api import FakeAsyncSession, InMemoryUserRepository
from tests.api.test_resumes_and_jobs_api import (
    InMemoryJobRepository,
    InMemoryResumeRepository,
)
from tests.unit.test_document_processing import build_minimal_pdf
from tests.unit.test_interview_workflow import ScriptedLLMProvider


class InMemoryLLMRunRepository:
    def __init__(self) -> None:
        self.runs: list[SimpleNamespace] = []

    async def create(self, _session: object, **kwargs: Any) -> SimpleNamespace:
        run = SimpleNamespace(id=uuid.uuid4(), created_at=datetime.now(UTC), **kwargs)
        self.runs.append(run)
        return run


class InMemoryInterviewRepository:
    def __init__(self, resume_repo: InMemoryResumeRepository) -> None:
        self.resume_repo = resume_repo
        self.sessions: dict[uuid.UUID, SimpleNamespace] = {}
        self.questions: dict[uuid.UUID, SimpleNamespace] = {}
        self.answers: dict[uuid.UUID, SimpleNamespace] = {}
        self.evaluations: dict[uuid.UUID, SimpleNamespace] = {}
        self.reports: dict[uuid.UUID, SimpleNamespace] = {}

    async def create_session(self, _session: object, **kwargs: Any) -> SimpleNamespace:
        interview = SimpleNamespace(
            id=uuid.uuid4(),
            current_question_index=0,
            completed_at=None,
            created_at=datetime.now(UTC),
            questions=[],
            answers=[],
            report=None,
            **kwargs,
        )
        self.sessions[interview.id] = interview
        return interview

    async def get_by_id_for_user(
        self,
        _session: object,
        interview_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        with_details: bool = False,
    ) -> SimpleNamespace | None:
        del with_details
        interview = self.sessions.get(interview_id)
        if interview is None or interview.user_id != user_id:
            return None
        return interview

    async def list_for_user(
        self,
        _session: object,
        user_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SimpleNamespace], int]:
        items = [s for s in self.sessions.values() if s.user_id == user_id]
        items.sort(key=lambda s: s.created_at, reverse=True)
        return items[offset : offset + limit], len(items)

    async def find_skill_by_normalized_name(
        self,
        _session: object,
        normalized_name: str,
    ) -> SimpleNamespace | None:
        return self.resume_repo.skills_by_norm.get(normalized_name)

    async def add_question(self, _session: object, **kwargs: Any) -> SimpleNamespace:
        skill = next(
            (s for s in self.resume_repo.skills_by_norm.values() if s.id == kwargs["skill_id"]),
            None,
        )
        q = SimpleNamespace(id=uuid.uuid4(), skill=skill, **kwargs)
        self.questions[q.id] = q
        self.sessions[q.session_id].questions.append(q)
        return q

    async def add_answer(self, _session: object, **kwargs: Any) -> SimpleNamespace:
        ans = SimpleNamespace(
            id=uuid.uuid4(),
            submitted_at=datetime.now(UTC),
            evaluation=None,
            **kwargs,
        )
        self.answers[ans.id] = ans
        return ans

    async def add_evaluation(self, _session: object, **kwargs: Any) -> SimpleNamespace:
        ev = SimpleNamespace(id=uuid.uuid4(), created_at=datetime.now(UTC), **kwargs)
        self.evaluations[ev.id] = ev
        self.answers[ev.answer_id].evaluation = ev
        return ev

    async def get_report_by_session_id(
        self,
        _session: object,
        session_id: uuid.UUID,
    ) -> SimpleNamespace | None:
        return self.reports.get(session_id)

    async def create_report(self, _session: object, **kwargs: Any) -> SimpleNamespace:
        report = SimpleNamespace(id=uuid.uuid4(), generated_at=datetime.now(UTC), **kwargs)
        self.reports[report.session_id] = report
        self.sessions[report.session_id].report = report
        return report


class InMemoryEvaluationRepository:
    def __init__(self, interview_repo: InMemoryInterviewRepository) -> None:
        self.interview_repo = interview_repo

    async def get_by_id_for_user(
        self,
        _session: object,
        evaluation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> SimpleNamespace | None:
        ev = self.interview_repo.evaluations.get(evaluation_id)
        if ev is None:
            return None
        ans = self.interview_repo.answers[ev.answer_id]
        interview = self.interview_repo.sessions[ans.session_id]
        return ev if interview.user_id == user_id else None

    async def list_for_interview_and_user(
        self,
        _session: object,
        interview_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[SimpleNamespace]:
        interview = self.interview_repo.sessions.get(interview_id)
        if interview is None or interview.user_id != user_id:
            return []
        return [
            ans.evaluation
            for ans in interview.answers
            if ans.evaluation is not None
        ]


def _q(text: str, topic: str = "PostgreSQL", difficulty: str = "intermediate") -> GeneratedQuestionOutput:
    return GeneratedQuestionOutput(
        question_text=text,
        topic=topic,
        difficulty=difficulty,  # type: ignore[arg-type]
        question_type="conceptual",
        skill_evaluated=topic,
        evaluation_criteria=["Secret criterion should never leak"],
        expected_concepts=["Secret expected concept"],
    )


def _ev(score: float, *, follow_up: bool = False) -> AnswerEvaluationOutput:
    return AnswerEvaluationOutput(
        correctness_score=score,
        conceptual_understanding_score=score,
        completeness_score=score,
        depth_score=score,
        communication_score=score,
        overall_score=score,
        strengths=["Good clarity"],
        weaknesses=["Needs deeper trade-off analysis"] if score < 80 else [],
        missing_concepts=["Write overhead"] if score < 80 else [],
        incorrect_statements=[],
        technical_feedback="Detailed technical feedback.",
        suggested_improvements=["Mention write cost."],
        meets_expected_standard=score >= 70,
        ideal_answer="Ideal answer explaining indexes and trade-offs.",
        follow_up_recommended=follow_up,
    )


@pytest.fixture
def phase4_env(tmp_path: Path) -> SimpleNamespace:
    user_repo = InMemoryUserRepository()
    resume_repo = InMemoryResumeRepository()
    job_repo = InMemoryJobRepository(resume_repo)
    interview_repo = InMemoryInterviewRepository(resume_repo)
    evaluation_repo = InMemoryEvaluationRepository(interview_repo)
    llm_run_repo = InMemoryLLMRunRepository()
    storage = LocalFileStorage(tmp_path)
    session = FakeAsyncSession()
    provider = ScriptedLLMProvider(
        [
            _q("Explain how B-tree indexing works in PostgreSQL."),
            _ev(65.0, follow_up=True),
            _q("How does write amplification affect PostgreSQL B-tree indexes?"),
            _ev(85.0, follow_up=False),
        ]
    )
    return SimpleNamespace(
        user_repo=user_repo,
        resume_repo=resume_repo,
        job_repo=job_repo,
        interview_repo=interview_repo,
        evaluation_repo=evaluation_repo,
        llm_run_repo=llm_run_repo,
        storage=storage,
        session=session,
        provider=provider,
    )


@pytest_asyncio.fixture
async def client(phase4_env: SimpleNamespace) -> AsyncGenerator[AsyncClient, None]:
    async def override_db() -> AsyncGenerator[FakeAsyncSession, None]:
        yield phase4_env.session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_auth_service] = lambda: AuthService(
        user_repository=phase4_env.user_repo  # type: ignore[arg-type]
    )
    app.dependency_overrides[get_resume_service] = lambda: ResumeService(
        resume_repository=phase4_env.resume_repo,  # type: ignore[arg-type]
        user_repository=phase4_env.user_repo,  # type: ignore[arg-type]
        storage=phase4_env.storage,
    )
    app.dependency_overrides[get_job_description_service] = lambda: JobDescriptionService(
        job_repository=phase4_env.job_repo,  # type: ignore[arg-type]
        resume_repository=phase4_env.resume_repo,  # type: ignore[arg-type]
    )
    app.dependency_overrides[get_interview_service] = lambda: InterviewService(
        interview_repository=phase4_env.interview_repo,  # type: ignore[arg-type]
        resume_repository=phase4_env.resume_repo,  # type: ignore[arg-type]
        job_repository=phase4_env.job_repo,  # type: ignore[arg-type]
        llm_run_repository=phase4_env.llm_run_repo,  # type: ignore[arg-type]
        llm_provider=phase4_env.provider,  # type: ignore[arg-type]
        min_questions_to_complete=2,
        max_follow_ups_per_topic=2,
    )
    app.dependency_overrides[get_evaluation_service] = lambda: EvaluationService(
        evaluation_repository=phase4_env.evaluation_repo,  # type: ignore[arg-type]
        interview_repository=phase4_env.interview_repo,  # type: ignore[arg-type]
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.dependency_overrides.clear()


async def _register(client: AsyncClient, email: str, name: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123", "full_name": name},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_interview_requires_auth(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/interviews")).status_code == 401
    assert (await client.get(f"/api/v1/evaluations/{uuid.uuid4()}")).status_code == 401


async def test_full_interview_lifecycle_ownership_and_no_rubric_leak(
    client: AsyncClient,
    phase4_env: SimpleNamespace,
) -> None:
    alice = await _register(client, "alice_int@example.com", "Alice")
    bob = await _register(client, "bob_int@example.com", "Bob")

    pdf = build_minimal_pdf("Backend engineer skilled in Python and FastAPI.")
    res_up = await client.post(
        "/api/v1/resumes",
        headers=alice,
        files={"file": ("alice.pdf", pdf, "application/pdf")},
    )
    resume_id = res_up.json()["id"]

    jd = await client.post(
        "/api/v1/job-descriptions",
        headers=alice,
        json={
            "title": "Junior Backend Engineer",
            "raw_text": "Required: Python, FastAPI, PostgreSQL.",
        },
    )
    job_id = jd.json()["id"]

    # Validation error for unsupported category.
    bad_cat = await client.post(
        "/api/v1/interviews",
        headers=alice,
        json={"category": "Cooking", "difficulty": "beginner"},
    )
    assert bad_cat.status_code == 422

    # Start interview.
    start = await client.post(
        "/api/v1/interviews",
        headers=alice,
        json={
            "resume_id": resume_id,
            "job_description_id": job_id,
            "category": "Backend Development",
            "difficulty": "intermediate",
            "max_questions": 2,
        },
    )
    assert start.status_code == 201
    interview = start.json()
    interview_id = interview["id"]
    q1 = interview["current_question"]

    # Internal expected_concepts / evaluation_criteria must NEVER leak to candidate responses.
    assert "expected_concepts" not in q1
    assert "evaluation_criteria" not in q1

    # Bob cannot access Alice's interview.
    assert (await client.get(f"/api/v1/interviews/{interview_id}", headers=bob)).status_code == 404
    assert (
        await client.post(
            f"/api/v1/interviews/{interview_id}/answer",
            headers=bob,
            json={"answer_text": "Trying to answer someone else's interview"},
        )
    ).status_code == 404

    # Early completion blocked before min_questions_to_complete is reached.
    early = await client.post(f"/api/v1/interviews/{interview_id}/complete", headers=alice)
    assert early.status_code == 409

    # Submit blank answer -> 422; submit unknown question_id -> 404.
    assert (
        await client.post(
            f"/api/v1/interviews/{interview_id}/answer",
            headers=alice,
            json={"answer_text": "   "},
        )
    ).status_code == 422
    assert (
        await client.post(
            f"/api/v1/interviews/{interview_id}/answer",
            headers=alice,
            json={"question_id": str(uuid.uuid4()), "answer_text": "Valid answer"},
        )
    ).status_code == 404

    # First valid answer triggers adaptive follow-up question.
    ans1 = await client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=alice,
        json={"question_id": q1["id"], "answer_text": "B-trees store sorted keys for lookup."},
    )
    assert ans1.status_code == 200
    body1 = ans1.json()
    eval1_id = body1["evaluation"]["id"]
    assert body1["action"] == "follow_up"
    assert body1["next_question"]["is_follow_up"] is True
    assert "expected_concepts" not in body1["next_question"]

    # Duplicate answer for Q1 is blocked.
    dup_ans = await client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=alice,
        json={"question_id": q1["id"], "answer_text": "Second attempt"},
    )
    assert dup_ans.status_code == 409

    # Evaluation ownership: Alice can read, Bob gets 404.
    assert (await client.get(f"/api/v1/evaluations/{eval1_id}", headers=alice)).status_code == 200
    assert (await client.get(f"/api/v1/evaluations/{eval1_id}", headers=bob)).status_code == 404

    # Second answer reaches max_questions=2 -> auto-completes and creates report.
    q2_id = body1["next_question"]["id"]
    ans2 = await client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=alice,
        json={"question_id": q2_id, "answer_text": "Extra indexes slow down writes."},
    )
    assert ans2.status_code == 200
    body2 = ans2.json()
    assert body2["interview_status"] == "completed"
    assert body2["action"] == "complete"
    assert body2["report"] is not None
    assert Decimal(str(body2["report"]["overall_score"])) == Decimal("75.00")

    # Answering a completed interview is blocked.
    after_done = await client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=alice,
        json={"answer_text": "One more answer"},
    )
    assert after_done.status_code == 409

    # Repeated completion returns the SAME report idempotently (no duplicates).
    repeat_complete = await client.post(
        f"/api/v1/interviews/{interview_id}/complete",
        headers=alice,
    )
    assert repeat_complete.status_code == 200
    assert repeat_complete.json()["id"] == body2["report"]["id"]
    assert len(phase4_env.interview_repo.reports) == 1

    # Report and evaluations endpoints enforce ownership.
    assert (
        await client.get(f"/api/v1/interviews/{interview_id}/report", headers=alice)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/interviews/{interview_id}/report", headers=bob)
    ).status_code == 404
    evals_resp = await client.get(
        f"/api/v1/interviews/{interview_id}/evaluations",
        headers=alice,
    )
    assert evals_resp.status_code == 200
    assert len(evals_resp.json()) == 2
    assert (
        await client.get(f"/api/v1/interviews/{interview_id}/evaluations", headers=bob)
    ).status_code == 404

    # LLM observability runs recorded for start + eval1 + follow-up + eval2.
    assert len(phase4_env.llm_run_repo.runs) == 4
    assert all(r.success is True for r in phase4_env.llm_run_repo.runs)
