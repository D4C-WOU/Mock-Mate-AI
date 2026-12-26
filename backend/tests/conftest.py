from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings


def get_test_database_url() -> str | None:
    """Return the configured database URL for integration tests, if any."""
    return settings.test_database_url or settings.database_url


@pytest_asyncio.fixture
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    database_url = get_test_database_url()
    if not database_url:
        pytest.skip(
            "TEST_DATABASE_URL / DATABASE_URL is not set; skipping live PostgreSQL tests. "
            "Configure backend/.env (see .env.example) and run `alembic upgrade head`."
        )

    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Yield an AsyncSession bound to a rolled-back outer transaction.

    Uses SAVEPOINT semantics so tests can safely trigger IntegrityError and
    rollback to a savepoint without polluting the database.
    """
    async with db_engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            autoflush=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            if transaction.is_active:
                await transaction.rollback()
