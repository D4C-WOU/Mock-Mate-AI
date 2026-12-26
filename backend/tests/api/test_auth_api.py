from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.dependencies import get_auth_service
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import get_db
from app.main import app
from app.services.auth_service import AuthService


class FakeAsyncSession:
    """Minimal AsyncSession stand-in for database-free API tests."""

    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class InMemoryUserRepository:
    """In-memory repository matching UserRepository's async interface."""

    def __init__(self) -> None:
        self.users_by_id: dict[uuid.UUID, SimpleNamespace] = {}
        self.users_by_email: dict[str, SimpleNamespace] = {}

    async def get_by_id(
        self,
        _session: object,
        user_id: uuid.UUID,
        *,
        with_profile: bool = False,
    ) -> SimpleNamespace | None:
        return self.users_by_id.get(user_id)

    async def get_by_email(
        self,
        _session: object,
        email: str,
        *,
        with_profile: bool = False,
    ) -> SimpleNamespace | None:
        return self.users_by_email.get(email)

    async def create_user_with_profile(
        self,
        _session: object,
        *,
        email: str,
        password_hash: str,
        full_name: str,
    ) -> SimpleNamespace:
        now = datetime.now(UTC)
        user_id = uuid.uuid4()
        profile = SimpleNamespace(
            id=uuid.uuid4(),
            user_id=user_id,
            full_name=full_name,
            experience_level=None,
            professional_summary=None,
            extracted_data={},
            created_at=now,
            updated_at=now,
        )
        user = SimpleNamespace(
            id=user_id,
            email=email,
            password_hash=password_hash,
            is_active=True,
            created_at=now,
            updated_at=now,
            candidate_profile=profile,
        )
        self.users_by_id[user_id] = user
        self.users_by_email[email] = user
        return user

    async def create_profile_for_user(
        self,
        _session: object,
        *,
        user: SimpleNamespace,
        full_name: str,
    ) -> SimpleNamespace:
        now = datetime.now(UTC)
        profile = SimpleNamespace(
            id=uuid.uuid4(),
            user_id=user.id,
            full_name=full_name,
            experience_level=None,
            professional_summary=None,
            extracted_data={},
            created_at=now,
            updated_at=now,
        )
        user.candidate_profile = profile
        return profile

    async def update_candidate_profile(
        self,
        _session: object,
        profile: SimpleNamespace,
        *,
        fields: dict[str, object],
    ) -> SimpleNamespace:
        for key, value in fields.items():
            setattr(profile, key, value)
        profile.updated_at = datetime.now(UTC)
        return profile


@pytest.fixture
def fake_repo() -> InMemoryUserRepository:
    return InMemoryUserRepository()


@pytest.fixture
def fake_session() -> FakeAsyncSession:
    return FakeAsyncSession()


@pytest_asyncio.fixture
async def client(
    fake_repo: InMemoryUserRepository,
    fake_session: FakeAsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db() -> AsyncGenerator[FakeAsyncSession, None]:
        yield fake_session

    def override_get_auth_service() -> AuthService:
        return AuthService(user_repository=fake_repo)  # type: ignore[arg-type]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_auth_service] = override_get_auth_service

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client

    app.dependency_overrides.clear()


async def test_health_endpoints(client: AsyncClient) -> None:
    root = await client.get("/health")
    v1 = await client.get("/api/v1/health")

    assert root.status_code == 200
    assert root.json() == {"status": "ok"}
    assert v1.status_code == 200
    assert v1.json() == {"status": "ok"}


async def test_register_sets_httponly_cookie_and_returns_user(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "  Ada@Example.COM ",
            "password": "StrongPassword123",
            "full_name": "  Ada Lovelace  ",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in"] == settings.access_token_expire_minutes * 60
    assert body["user"]["email"] == "ada@example.com"
    assert body["user"]["candidate_profile"]["full_name"] == "Ada Lovelace"
    assert "password_hash" not in body["user"]

    set_cookie = resp.headers.get("set-cookie", "").lower()
    assert settings.auth_cookie_name in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie


async def test_register_duplicate_email_returns_409(client: AsyncClient) -> None:
    payload = {
        "email": "dup@example.com",
        "password": "StrongPassword123",
        "full_name": "Grace Hopper",
    }
    first = await client.post("/api/v1/auth/register", json=payload)
    second = await client.post("/api/v1/auth/register", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["code"] == "email_already_registered"


async def test_register_validation_errors(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "short", "full_name": "   "},
    )
    assert resp.status_code == 422


async def test_login_success_and_invalid_credentials(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "dev@example.com",
            "password": "StrongPassword123",
            "full_name": "Dev User",
        },
    )

    ok = await client.post(
        "/api/v1/auth/login",
        json={"email": "DEV@example.com", "password": "StrongPassword123"},
    )
    assert ok.status_code == 200
    assert ok.json()["access_token"]
    assert ok.json()["user"]["email"] == "dev@example.com"

    bad_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": "dev@example.com", "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401
    assert bad_pw.json()["code"] == "invalid_credentials"

    unknown = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword!"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["code"] == "invalid_credentials"


async def test_inactive_user_rejected(
    client: AsyncClient,
    fake_repo: InMemoryUserRepository,
) -> None:
    user = await fake_repo.create_user_with_profile(
        None,
        email="inactive@example.com",
        password_hash=hash_password("StrongPassword123"),
        full_name="Inactive User",
    )
    user.is_active = False

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@example.com", "password": "StrongPassword123"},
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == "inactive_user"


async def test_me_accepts_cookie_and_bearer_and_rejects_missing(client: AsyncClient) -> None:
    missing = await client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.json()["code"] == "missing_token"

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "cookie@example.com",
            "password": "StrongPassword123",
            "full_name": "Cookie User",
        },
    )
    token = reg.json()["access_token"]

    # Cookie auth (AsyncClient stores Set-Cookie automatically).
    via_cookie = await client.get("/api/v1/auth/me")
    assert via_cookie.status_code == 200
    assert via_cookie.json()["email"] == "cookie@example.com"

    # Logout clears cookie.
    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    after_logout = await client.get("/api/v1/auth/me")
    assert after_logout.status_code == 401

    # Bearer header auth works independently of cookies.
    via_bearer = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert via_bearer.status_code == 200
    assert via_bearer.json()["email"] == "cookie@example.com"


async def test_update_own_profile(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "profile@example.com",
            "password": "StrongPassword123",
            "full_name": "Initial Name",
        },
    )

    resp = await client.patch(
        "/api/v1/users/me/profile",
        json={
            "full_name": "  Updated Name ",
            "experience_level": "fresh_graduate",
            "professional_summary": "Focused on Python and PostgreSQL.",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["full_name"] == "Updated Name"
    assert body["experience_level"] == "fresh_graduate"
    assert body["professional_summary"] == "Focused on Python and PostgreSQL."

    blank_name = await client.patch("/api/v1/users/me/profile", json={"full_name": "   "})
    assert blank_name.status_code == 422
