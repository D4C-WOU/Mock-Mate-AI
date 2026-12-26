from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request, Response
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.db.session import get_db
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.evaluation_service import EvaluationService
from app.services.interview_service import InterviewService
from app.services.job_description_service import JobDescriptionService
from app.services.knowledge_service import KnowledgeService
from app.services.resume_service import ResumeService

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)


def get_auth_service() -> AuthService:
    """Provide an AuthService instance for request handlers."""
    return AuthService()


def get_resume_service() -> ResumeService:
    """Provide a ResumeService instance for request handlers."""
    return ResumeService()


def get_job_description_service() -> JobDescriptionService:
    """Provide a JobDescriptionService instance for request handlers."""
    return JobDescriptionService()


def get_interview_service() -> InterviewService:
    """Provide an InterviewService instance for request handlers."""
    return InterviewService()


def get_evaluation_service() -> EvaluationService:
    """Provide an EvaluationService instance for request handlers."""
    return EvaluationService()


def get_knowledge_service() -> KnowledgeService:
    """Provide a KnowledgeService instance for request handlers."""
    return KnowledgeService()


def get_retriever() -> Retriever:
    """Provide a Retriever instance for request handlers."""
    from app.ai.retrieval.retriever import Retriever

    return Retriever()


def set_auth_cookie(response: Response, token: str, max_age: int) -> None:
    """Attach the short-lived access token as an HTTP-only cookie."""
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        max_age=max_age,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        domain=settings.auth_cookie_domain,
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    """Clear the HTTP-only access token cookie."""
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        domain=settings.auth_cookie_domain,
        path="/",
    )


def get_access_token(
    request: Request,
    bearer_token: Annotated[str | None, Depends(oauth2_scheme)],
) -> str:
    """Extract access token from Authorization header first, then HTTP-only cookie."""
    if bearer_token:
        return bearer_token

    cookie_token = request.cookies.get(settings.auth_cookie_name)
    if cookie_token:
        return cookie_token

    raise AuthenticationError("Authentication required.", code="missing_token")


async def get_current_user(
    token: Annotated[str, Depends(get_access_token)],
    db: Annotated[AsyncSession, Depends(get_db)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Resolve the currently authenticated active user from the access token."""
    return await auth_service.get_authenticated_user(db, token)
