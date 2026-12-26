from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    evaluations,
    health,
    interviews,
    job_descriptions,
    knowledge,
    resumes,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(resumes.router)
api_router.include_router(job_descriptions.router)
api_router.include_router(interviews.router)
api_router.include_router(evaluations.router)
api_router.include_router(knowledge.router)
