from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.ai.document_processing.extractor import ExtractedSkill, ExtractedSkillRequirement
from app.ai.document_processing.parser import LocalFileStorage
from app.api.dependencies import (
    get_auth_service,
    get_job_description_service,
    get_resume_service,
)
from app.db.session import get_db
from app.main import app
from app.services.auth_service import AuthService
from app.services.job_description_service import JobDescriptionService
from app.services.resume_service import ResumeService
from tests.api.test_auth_api import FakeAsyncSession, InMemoryUserRepository
from tests.unit.test_document_processing import build_minimal_pdf


class InMemoryResumeRepository:
    def __init__(self) -> None:
        self.resumes: dict[uuid.UUID, SimpleNamespace] = {}
        self.skills_by_norm: dict[str, SimpleNamespace] = {}
        self.candidate_skills: dict[tuple[uuid.UUID, uuid.UUID], SimpleNamespace] = {}

    async def create(
        self,
        _session: object,
        *,
        user_id: uuid.UUID,
        original_filename: str,
        storage_key: str,
        file_type: str,
        file_size: int,
        extracted_text: str | None,
        parse_status: str,
    ) -> SimpleNamespace:
        resume = SimpleNamespace(
            id=uuid.uuid4(),
            user_id=user_id,
            original_filename=original_filename,
            storage_key=storage_key,
            file_type=file_type,
            file_size=file_size,
            extracted_text=extracted_text,
            parse_status=parse_status,
            uploaded_at=datetime.now(UTC),
        )
        self.resumes[resume.id] = resume
        return resume

    async def get_by_id_for_user(
        self,
        _session: object,
        resume_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> SimpleNamespace | None:
        resume = self.resumes.get(resume_id)
        if resume is None or resume.user_id != user_id:
            return None
        return resume

    async def list_for_user(
        self,
        _session: object,
        user_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SimpleNamespace], int]:
        items = [r for r in self.resumes.values() if r.user_id == user_id]
        items.sort(key=lambda r: r.uploaded_at, reverse=True)
        return items[offset : offset + limit], len(items)

    async def delete(self, _session: object, resume: SimpleNamespace) -> None:
        self.resumes.pop(resume.id, None)
        for cs in self.candidate_skills.values():
            if cs.source_resume_id == resume.id:
                cs.source_resume_id = None

    async def upsert_skills(
        self,
        _session: object,
        extracted: list[ExtractedSkill],
    ) -> dict[str, SimpleNamespace]:
        for item in extracted:
            if item.normalized_name not in self.skills_by_norm:
                self.skills_by_norm[item.normalized_name] = SimpleNamespace(
                    id=uuid.uuid4(),
                    name=item.name,
                    normalized_name=item.normalized_name,
                    category=item.category,
                )
        return self.skills_by_norm

    async def upsert_candidate_skills(
        self,
        _session: object,
        *,
        candidate_profile_id: uuid.UUID,
        source_resume_id: uuid.UUID,
        extracted: list[ExtractedSkill],
    ) -> list[SimpleNamespace]:
        skills_map = await self.upsert_skills(_session, extracted)
        saved: list[SimpleNamespace] = []
        for item in extracted:
            skill = skills_map[item.normalized_name]
            key = (candidate_profile_id, skill.id)
            cs = self.candidate_skills.get(key)
            if cs is None:
                cs = SimpleNamespace(
                    id=uuid.uuid4(),
                    candidate_profile_id=candidate_profile_id,
                    skill_id=skill.id,
                    skill=skill,
                    evidence_text=item.evidence_text,
                    proficiency_estimate=None,
                    evidence_status="extracted",
                    source_resume_id=source_resume_id,
                )
                self.candidate_skills[key] = cs
            else:
                cs.evidence_text = item.evidence_text
                cs.source_resume_id = source_resume_id
            saved.append(cs)
        return saved

    async def list_candidate_skills(
        self,
        _session: object,
        candidate_profile_id: uuid.UUID,
        *,
        source_resume_id: uuid.UUID | None = None,
    ) -> list[SimpleNamespace]:
        return [
            cs
            for cs in self.candidate_skills.values()
            if cs.candidate_profile_id == candidate_profile_id
            and (source_resume_id is None or cs.source_resume_id == source_resume_id)
        ]


class InMemoryJobRepository:
    def __init__(self, resume_repo: InMemoryResumeRepository) -> None:
        self.resume_repo = resume_repo
        self.jobs: dict[uuid.UUID, SimpleNamespace] = {}

    def _build_requirements(
        self,
        job_id: uuid.UUID,
        requirements: list[ExtractedSkillRequirement],
    ) -> list[SimpleNamespace]:
        built: list[SimpleNamespace] = []
        for req in requirements:
            skill = self.resume_repo.skills_by_norm.get(req.normalized_name)
            if skill is None:
                skill = SimpleNamespace(
                    id=uuid.uuid4(),
                    name=req.name,
                    normalized_name=req.normalized_name,
                    category=req.category,
                )
                self.resume_repo.skills_by_norm[req.normalized_name] = skill
            built.append(
                SimpleNamespace(
                    id=uuid.uuid4(),
                    job_description_id=job_id,
                    skill_id=skill.id,
                    skill_name=req.name,
                    requirement_type=req.requirement_type,
                    priority=req.priority,
                    evidence_text=req.evidence_text,
                )
            )
        return built

    async def create_with_requirements(
        self,
        _session: object,
        *,
        user_id: uuid.UUID,
        title: str,
        company_name: str | None,
        raw_text: str,
        experience_requirement: str | None,
        requirements: list[ExtractedSkillRequirement],
    ) -> SimpleNamespace:
        job_id = uuid.uuid4()
        job = SimpleNamespace(
            id=job_id,
            user_id=user_id,
            title=title,
            company_name=company_name,
            raw_text=raw_text,
            experience_requirement=experience_requirement,
            created_at=datetime.now(UTC),
            skill_requirements=self._build_requirements(job_id, requirements),
        )
        self.jobs[job_id] = job
        return job

    async def get_by_id_for_user(
        self,
        _session: object,
        job_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        with_requirements: bool = False,
    ) -> SimpleNamespace | None:
        job = self.jobs.get(job_id)
        if job is None or job.user_id != user_id:
            return None
        return job

    async def list_for_user(
        self,
        _session: object,
        user_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SimpleNamespace], int]:
        items = [j for j in self.jobs.values() if j.user_id == user_id]
        items.sort(key=lambda j: j.created_at, reverse=True)
        return items[offset : offset + limit], len(items)

    async def update_job(
        self,
        _session: object,
        job: SimpleNamespace,
        *,
        fields: dict[str, object],
        new_requirements: list[ExtractedSkillRequirement] | None = None,
    ) -> SimpleNamespace:
        for key, value in fields.items():
            setattr(job, key, value)
        if new_requirements is not None:
            job.skill_requirements = self._build_requirements(job.id, new_requirements)
        return job

    async def delete(self, _session: object, job: SimpleNamespace) -> None:
        self.jobs.pop(job.id, None)


@pytest.fixture
def phase3_env(tmp_path: Path) -> SimpleNamespace:
    user_repo = InMemoryUserRepository()
    resume_repo = InMemoryResumeRepository()
    job_repo = InMemoryJobRepository(resume_repo)
    storage = LocalFileStorage(tmp_path)
    session = FakeAsyncSession()
    return SimpleNamespace(
        user_repo=user_repo,
        resume_repo=resume_repo,
        job_repo=job_repo,
        storage=storage,
        storage_root=tmp_path,
        session=session,
    )


@pytest_asyncio.fixture
async def client(phase3_env: SimpleNamespace) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db() -> AsyncGenerator[FakeAsyncSession, None]:
        yield phase3_env.session

    def override_auth() -> AuthService:
        return AuthService(user_repository=phase3_env.user_repo)  # type: ignore[arg-type]

    def override_resume() -> ResumeService:
        return ResumeService(
            resume_repository=phase3_env.resume_repo,  # type: ignore[arg-type]
            user_repository=phase3_env.user_repo,  # type: ignore[arg-type]
            storage=phase3_env.storage,
            max_size_bytes=50_000,
        )

    def override_job() -> JobDescriptionService:
        return JobDescriptionService(
            job_repository=phase3_env.job_repo,  # type: ignore[arg-type]
            resume_repository=phase3_env.resume_repo,  # type: ignore[arg-type]
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_auth_service] = override_auth
    app.dependency_overrides[get_resume_service] = override_resume
    app.dependency_overrides[get_job_description_service] = override_job

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.dependency_overrides.clear()


async def _register_and_headers(client: AsyncClient, email: str, name: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123", "full_name": name},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_unauthenticated_requests_rejected(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/resumes")).status_code == 401
    assert (await client.get("/api/v1/resumes/skills")).status_code == 401
    assert (await client.get("/api/v1/job-descriptions")).status_code == 401


async def test_resume_upload_parse_list_delete_and_owner_isolation(
    client: AsyncClient,
    phase3_env: SimpleNamespace,
) -> None:
    alice = await _register_and_headers(client, "alice@example.com", "Alice")
    bob = await _register_and_headers(client, "bob@example.com", "Bob")

    pdf_bytes = build_minimal_pdf("Skills: Python, FastAPI, PostgreSQL, Docker")
    upload = await client.post(
        "/api/v1/resumes",
        headers=alice,
        files={"file": ("alice_cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload.status_code == 201
    body = upload.json()
    resume_id = body["id"]
    assert body["parse_status"] == "completed"
    assert body["original_filename"] == "alice_cv.pdf"
    assert (phase3_env.storage_root / body["storage_key"]).exists()

    skill_norms = {s["skill"]["normalized_name"] for s in body["extracted_skills"]}
    assert {"python", "fastapi", "postgresql", "docker"}.issubset(skill_norms)

    # Skills endpoint returns Alice's extracted skills.
    my_skills = await client.get("/api/v1/resumes/skills", headers=alice)
    assert my_skills.status_code == 200
    assert {s["skill"]["normalized_name"] for s in my_skills.json()} == skill_norms

    # Owner scoping: Bob cannot view or delete Alice's resume.
    assert (await client.get(f"/api/v1/resumes/{resume_id}", headers=bob)).status_code == 404
    assert (await client.delete(f"/api/v1/resumes/{resume_id}", headers=bob)).status_code == 404

    # Alice can list and delete her resume; file is removed from disk.
    listed = await client.get("/api/v1/resumes", headers=alice)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    deleted = await client.delete(f"/api/v1/resumes/{resume_id}", headers=alice)
    assert deleted.status_code == 204
    assert not (phase3_env.storage_root / body["storage_key"]).exists()


async def test_resume_upload_validation_errors(client: AsyncClient) -> None:
    alice = await _register_and_headers(client, "val@example.com", "Val")

    empty = await client.post(
        "/api/v1/resumes",
        headers=alice,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty.status_code == 400

    wrong_type = await client.post(
        "/api/v1/resumes",
        headers=alice,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert wrong_type.status_code == 415

    fake_pdf = await client.post(
        "/api/v1/resumes",
        headers=alice,
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
    )
    assert fake_pdf.status_code == 415

    oversized = await client.post(
        "/api/v1/resumes",
        headers=alice,
        files={"file": ("huge.pdf", b"%PDF-1.4" + b"0" * 60_000, "application/pdf")},
    )
    assert oversized.status_code == 413


async def test_job_descriptions_crud_and_skill_gap(client: AsyncClient) -> None:
    alice = await _register_and_headers(client, "alice_jd@example.com", "Alice")
    bob = await _register_and_headers(client, "bob_jd@example.com", "Bob")

    pdf_bytes = build_minimal_pdf("Backend developer using Python, FastAPI, Git, and Docker.")
    up = await client.post(
        "/api/v1/resumes",
        headers=alice,
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201

    create = await client.post(
        "/api/v1/job-descriptions",
        headers=alice,
        json={
            "title": "Junior Backend Engineer",
            "company_name": "Acme Corp",
            "experience_requirement": "0-2 years",
            "raw_text": (
                "Required: Python, FastAPI, PostgreSQL\n"
                "Preferred: Docker, Kubernetes"
            ),
        },
    )
    assert create.status_code == 201
    job = create.json()
    job_id = job["id"]
    reqs = {r["skill_name"]: r["requirement_type"] for r in job["skill_requirements"]}
    assert reqs == {
        "Python": "required",
        "FastAPI": "required",
        "PostgreSQL": "required",
        "Docker": "preferred",
        "Kubernetes": "preferred",
    }

    # Owner isolation: Bob cannot read, update, delete, or analyze Alice's JD.
    assert (await client.get(f"/api/v1/job-descriptions/{job_id}", headers=bob)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/job-descriptions/{job_id}",
            headers=bob,
            json={"title": "Hacked"},
        )
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/job-descriptions/{job_id}/skill-gap", headers=bob)
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/job-descriptions/{job_id}", headers=bob)
    ).status_code == 404

    # Skill gap compares Alice's extracted resume skills against JD requirements.
    gap_resp = await client.get(f"/api/v1/job-descriptions/{job_id}/skill-gap", headers=alice)
    assert gap_resp.status_code == 200
    gap = gap_resp.json()
    assert gap["required_count"] == 3
    assert gap["preferred_count"] == 2
    assert gap["match_percentage"] == 66.7
    assert {s["normalized_name"] for s in gap["matched_skills"]} == {
        "python",
        "fastapi",
        "docker",
    }
    assert {s["normalized_name"] for s in gap["missing_required_skills"]} == {"postgresql"}
    assert {s["normalized_name"] for s in gap["missing_preferred_skills"]} == {"kubernetes"}

    # Updating raw_text re-extracts skill requirements.
    updated = await client.patch(
        f"/api/v1/job-descriptions/{job_id}",
        headers=alice,
        json={"raw_text": "Must know Python and FastAPI for backend services."},
    )
    assert updated.status_code == 200
    assert {r["skill_name"] for r in updated.json()["skill_requirements"]} == {"Python", "FastAPI"}

    deleted = await client.delete(f"/api/v1/job-descriptions/{job_id}", headers=alice)
    assert deleted.status_code == 204
