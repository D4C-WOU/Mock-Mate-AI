from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.db.init_db import check_database_connection, check_pgvector_extension
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness check (does not query the database)."""
    return HealthResponse(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def readiness(response: Response) -> ReadinessResponse:
    """Readiness check verifying PostgreSQL connectivity and pgvector extension."""
    try:
        await check_database_connection()
        has_pgvector = await check_pgvector_extension()
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(status="unavailable", database="unavailable", pgvector="unknown")

    if not has_pgvector:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(status="degraded", database="ok", pgvector="missing")

    return ReadinessResponse(status="ok", database="ok", pgvector="ok")
