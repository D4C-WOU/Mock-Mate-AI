from __future__ import annotations

import uuid

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppException(Exception):
    """Base domain exception mapped to a consistent HTTP JSON error response."""

    def __init__(
        self,
        detail: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "bad_request",
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.code = code
        self.headers = headers


class AuthenticationError(AppException):
    def __init__(
        self,
        detail: str = "Invalid authentication credentials.",
        *,
        code: str = "authentication_failed",
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_401_UNAUTHORIZED,
            code=code,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenError(AppException):
    def __init__(
        self,
        detail: str = "You do not have permission to perform this action.",
        *,
        code: str = "forbidden",
    ) -> None:
        super().__init__(detail, status_code=status.HTTP_403_FORBIDDEN, code=code)


class NotFoundError(AppException):
    def __init__(
        self,
        detail: str = "Resource not found.",
        *,
        code: str = "not_found",
    ) -> None:
        super().__init__(detail, status_code=status.HTTP_404_NOT_FOUND, code=code)


class ConflictError(AppException):
    def __init__(
        self,
        detail: str = "Resource already exists.",
        *,
        code: str = "conflict",
    ) -> None:
        super().__init__(detail, status_code=status.HTTP_409_CONFLICT, code=code)


class IngestionError(AppException):
    """Raised when document ingestion/reprocessing fails.

    Defaults to a 502 (upstream embedding/processing failure) with a
    document_id for traceability. The service marks the document ``failed``.
    """

    def __init__(
        self,
        detail: str,
        *,
        code: str = "ingestion_failed",
        document_id: uuid.UUID | None = None,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
    ) -> None:
        super().__init__(detail, status_code=status_code, code=code)
        self.document_id = document_id


def register_exception_handlers(app: FastAPI) -> None:
    """Attach domain exception handlers returning JSON with detail and error code."""

    @app.exception_handler(AppException)
    async def handle_app_exception(_request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
            headers=exc.headers,
        )
