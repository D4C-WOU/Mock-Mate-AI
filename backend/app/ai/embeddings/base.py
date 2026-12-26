from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from fastapi import status
from pydantic import BaseModel

from app.core.exceptions import AppException

T = TypeVar("T", bound=BaseModel)


class EmbeddingError(AppException):
    """Base error raised by embedding providers without fabricating output."""

    def __init__(
        self,
        detail: str,
        *,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        code: str = "embedding_provider_error",
        provider: str = "unknown",
        model: str = "unknown",
        latency_ms: int | None = None,
        error_type: str = "provider_error",
    ) -> None:
        super().__init__(detail, status_code=status_code, code=code)
        self.provider = provider
        self.model = model
        self.latency_ms = latency_ms
        self.error_type = error_type


class EmbeddingConfigurationError(EmbeddingError):
    def __init__(
        self,
        detail: str,
        *,
        provider: str = "unknown",
        model: str = "unconfigured",
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="embedding_not_configured",
            provider=provider,
            model=model,
            error_type="configuration_error",
        )


class EmbeddingTimeoutError(EmbeddingError):
    def __init__(
        self,
        detail: str = "The embedding provider timed out while processing the request.",
        *,
        provider: str = "unknown",
        model: str = "unknown",
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="embedding_timeout",
            provider=provider,
            model=model,
            latency_ms=latency_ms,
            error_type="timeout",
        )


class EmbeddingRateLimitError(EmbeddingError):
    def __init__(
        self,
        detail: str = "The embedding provider rate limit was reached. Please retry shortly.",
        *,
        provider: str = "unknown",
        model: str = "unknown",
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="embedding_rate_limited",
            provider=provider,
            model=model,
            latency_ms=latency_ms,
            error_type="rate_limit",
        )


class EmbeddingInvalidDimensionError(EmbeddingError):
    def __init__(
        self,
        detail: str,
        *,
        provider: str = "unknown",
        model: str = "unknown",
        expected_dimension: int | None = None,
        actual_dimension: int | None = None,
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="embedding_invalid_dimension",
            provider=provider,
            model=model,
            error_type="invalid_dimension",
        )
        self.expected_dimension = expected_dimension
        self.actual_dimension = actual_dimension


@dataclass(frozen=True, slots=True)
class EmbeddingUsage:
    input_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class EmbeddingResult(Generic[T]):
    """Embedding output paired with provider observability metadata."""

    data: T
    provider: str
    model: str
    dimension: int
    latency_ms: int
    usage: EmbeddingUsage


class EmbeddingVector(BaseModel):
    """A single embedding vector with its dimension."""

    model_config = {"frozen": True}

    values: list[float]
    dimension: int


class EmbeddingProvider(Protocol):
    """Vendor-agnostic interface for text embedding generation."""

    provider_name: str
    model_name: str
    dimension: int

    async def embed_text(self, *, text: str, operation: str) -> EmbeddingResult[EmbeddingVector]:
        ...

    async def embed_texts(
        self, *, texts: list[str], operation: str
    ) -> EmbeddingResult[list[EmbeddingVector]]:
        ...
