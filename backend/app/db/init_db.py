from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.session import get_engine


async def check_database_connection(engine: AsyncEngine | None = None) -> None:
    """Verify database connectivity without creating or modifying tables.

    Schema creation and changes are managed exclusively through Alembic migrations.
    """
    target_engine = engine or get_engine()
    async with target_engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


async def check_pgvector_extension(engine: AsyncEngine | None = None) -> bool:
    """Return True if the pgvector extension is installed in the target database."""
    target_engine = engine or get_engine()
    async with target_engine.connect() as connection:
        result = await connection.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
        )
        return bool(result.scalar_one())


async def init_db(engine: AsyncEngine | None = None) -> None:
    """Perform startup database readiness checks (does not call Base.metadata.create_all)."""
    await check_database_connection(engine)
    if not await check_pgvector_extension(engine):
        raise RuntimeError(
            "The pgvector extension is not enabled in this database. "
            "Run Alembic migrations (`alembic upgrade head`) before starting the application."
        )
