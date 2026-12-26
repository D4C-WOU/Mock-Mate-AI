from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Generic, Protocol, TypeVar

from fastapi import status
from pydantic import BaseModel

from app.core.exceptions import AppException

T = TypeVar("T", bound=BaseModel)


class LLMError(AppException):
    """Base error raised by LLM providers without fabricating output."""

    def __init__(
        self,
        detail: str,
        *,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        code: str = "llm_provider_error",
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


class LLMConfigurationError(LLMError):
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
            code="llm_not_configured",
            provider=provider,
            model=model,
            error_type="configuration_error",
        )


class LLMTimeoutError(LLMError):
    def __init__(
        self,
        detail: str = "The AI provider timed out while processing the request.",
        *,
        provider: str = "unknown",
        model: str = "unknown",
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="llm_timeout",
            provider=provider,
            model=model,
            latency_ms=latency_ms,
            error_type="timeout",
        )


class LLMRateLimitError(LLMError):
    def __init__(
        self,
        detail: str = "The AI provider rate limit was reached. Please retry shortly.",
        *,
        provider: str = "unknown",
        model: str = "unknown",
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="llm_rate_limited",
            provider=provider,
            model=model,
            latency_ms=latency_ms,
            error_type="rate_limit",
        )


class LLMInvalidOutputError(LLMError):
    def __init__(
        self,
        detail: str = "The AI provider returned an invalid structured response.",
        *,
        provider: str = "unknown",
        model: str = "unknown",
        latency_ms: int | None = None,
    ) -> None:
        super().__init__(
            detail,
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="llm_invalid_output",
            provider=provider,
            model=model,
            latency_ms=latency_ms,
            error_type="invalid_output",
        )


@dataclass(frozen=True, slots=True)
class LLMUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class LLMResult(Generic[T]):
    data: T
    provider: str
    model: str
    latency_ms: int
    usage: LLMUsage
    estimated_cost: Decimal | None = None


def estimate_token_cost(
    usage: LLMUsage,
    *,
    input_price_per_1m_tokens: float | None,
    output_price_per_1m_tokens: float | None,
) -> Decimal | None:
    """Compute estimated USD cost only when both pricing and token counts are available."""
    if input_price_per_1m_tokens is None or output_price_per_1m_tokens is None:
        return None
    if usage.input_tokens is None and usage.output_tokens is None:
        return None

    input_cost = Decimal(usage.input_tokens or 0) * Decimal(str(input_price_per_1m_tokens))
    output_cost = Decimal(usage.output_tokens or 0) * Decimal(str(output_price_per_1m_tokens))
    total = (input_cost + output_cost) / Decimal("1000000")
    return total.quantize(Decimal("0.000001"))


def extract_usage_metadata(raw_message: Any) -> LLMUsage:
    """Extract token usage safely from a LangChain AIMessage or response dict."""
    if raw_message is None:
        return LLMUsage()

    meta = getattr(raw_message, "usage_metadata", None)
    if isinstance(meta, dict):
        in_tok = meta.get("input_tokens")
        out_tok = meta.get("output_tokens")
        return LLMUsage(
            input_tokens=int(in_tok) if isinstance(in_tok, (int, float)) and in_tok >= 0 else None,
            output_tokens=(
                int(out_tok) if isinstance(out_tok, (int, float)) and out_tok >= 0 else None
            ),
        )

    response_meta = getattr(raw_message, "response_metadata", None)
    if isinstance(response_meta, dict):
        token_usage = response_meta.get("token_usage") or response_meta.get("usage_metadata")
        if isinstance(token_usage, dict):
            in_tok = token_usage.get("prompt_tokens") or token_usage.get("input_tokens")
            out_tok = token_usage.get("completion_tokens") or token_usage.get("output_tokens")
            return LLMUsage(
                input_tokens=(
                    int(in_tok) if isinstance(in_tok, (int, float)) and in_tok >= 0 else None
                ),
                output_tokens=(
                    int(out_tok) if isinstance(out_tok, (int, float)) and out_tok >= 0 else None
                ),
            )

    return LLMUsage()


class LLMProvider(Protocol):
    """Vendor-agnostic interface for structured LLM generation."""

    provider_name: str
    model_name: str

    async def generate_structured(
        self,
        schema: type[T],
        *,
        system_prompt: str,
        user_prompt: str,
        operation: str,
        temperature: float = 0.2,
    ) -> LLMResult[T]: ...
