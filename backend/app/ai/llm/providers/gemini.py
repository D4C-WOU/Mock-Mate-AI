from __future__ import annotations

import asyncio
import time
from typing import Any, TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ValidationError

from app.ai.llm.base import (
    LLMConfigurationError,
    LLMError,
    LLMInvalidOutputError,
    LLMRateLimitError,
    LLMResult,
    LLMTimeoutError,
    estimate_token_cost,
    extract_usage_metadata,
)

T = TypeVar("T", bound=BaseModel)


def _is_rate_limit_error(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    message = str(exc).lower()
    return (
        "ratelimit" in name
        or "resourceexhausted" in name
        or "429" in message
        or "rate limit" in message
        or "quota exceeded" in message
    )


class GeminiLLMProvider:
    """Google Gemini structured-output adapter built on langchain-google-genai."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str | None,
        model_name: str | None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        input_price_per_1m_tokens: float | None = None,
        output_price_per_1m_tokens: float | None = None,
        client: Any | None = None,
    ) -> None:
        if client is None:
            if not api_key:
                raise LLMConfigurationError(
                    "GEMINI_API_KEY is not configured. Set it in backend/.env.",
                    provider=self.provider_name,
                    model=model_name or "unconfigured",
                )
            if not model_name:
                raise LLMConfigurationError(
                    "GEMINI_MODEL is not configured. Set a currently supported Gemini model "
                    "identifier in backend/.env.",
                    provider=self.provider_name,
                    model="unconfigured",
                )

        self.api_key = api_key
        self.model_name = model_name or "unconfigured"
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(0, max_retries)
        self.input_price_per_1m_tokens = input_price_per_1m_tokens
        self.output_price_per_1m_tokens = output_price_per_1m_tokens
        self._client = client

    def _get_client(self, *, temperature: float) -> Any:
        if self._client is not None:
            return self._client
        return ChatGoogleGenerativeAI(
            model=self.model_name,
            google_api_key=self.api_key,
            temperature=temperature,
            max_retries=0,
        )

    async def generate_structured(
        self,
        schema: type[T],
        *,
        system_prompt: str,
        user_prompt: str,
        operation: str,
        temperature: float = 0.2,
    ) -> LLMResult[T]:
        del operation  # Used by callers/observability layer; kept in shared signature.
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]

        start = time.perf_counter()
        last_error: LLMError | None = None

        for attempt in range(self.max_retries + 1):
            try:
                client = self._get_client(temperature=temperature)
                runnable = client.with_structured_output(schema, include_raw=True)
                response = await asyncio.wait_for(
                    runnable.ainvoke(messages),
                    timeout=self.timeout_seconds,
                )
                latency_ms = int((time.perf_counter() - start) * 1000)

                if isinstance(response, dict) and (
                    "parsed" in response or "parsing_error" in response or "raw" in response
                ):
                    raw_message = response.get("raw")
                    parsing_error = response.get("parsing_error")
                    parsed = response.get("parsed")
                    if parsing_error is not None or parsed is None:
                        raise LLMInvalidOutputError(
                            f"Model returned malformed structured output: {parsing_error}",
                            provider=self.provider_name,
                            model=self.model_name,
                            latency_ms=latency_ms,
                        )
                else:
                    raw_message = None
                    parsed = response

                validated = (
                    parsed
                    if isinstance(parsed, schema)
                    else schema.model_validate(parsed)
                )
                usage = extract_usage_metadata(raw_message)
                cost = estimate_token_cost(
                    usage,
                    input_price_per_1m_tokens=self.input_price_per_1m_tokens,
                    output_price_per_1m_tokens=self.output_price_per_1m_tokens,
                )
                return LLMResult(
                    data=validated,
                    provider=self.provider_name,
                    model=self.model_name,
                    latency_ms=latency_ms,
                    usage=usage,
                    estimated_cost=cost,
                )
            except LLMInvalidOutputError as exc:
                last_error = exc
                if attempt < self.max_retries:
                    continue
                raise
            except ValidationError as exc:
                latency_ms = int((time.perf_counter() - start) * 1000)
                last_error = LLMInvalidOutputError(
                    f"Structured output failed schema validation: {exc}",
                    provider=self.provider_name,
                    model=self.model_name,
                    latency_ms=latency_ms,
                )
                if attempt < self.max_retries:
                    continue
                raise last_error from exc
            except TimeoutError as exc:
                latency_ms = int((time.perf_counter() - start) * 1000)
                last_error = LLMTimeoutError(
                    provider=self.provider_name,
                    model=self.model_name,
                    latency_ms=latency_ms,
                )
                if attempt < self.max_retries:
                    continue
                raise last_error from exc
            except Exception as exc:
                latency_ms = int((time.perf_counter() - start) * 1000)
                if _is_rate_limit_error(exc):
                    raise LLMRateLimitError(
                        provider=self.provider_name,
                        model=self.model_name,
                        latency_ms=latency_ms,
                    ) from exc
                raise LLMError(
                    f"AI provider request failed: {type(exc).__name__}",
                    provider=self.provider_name,
                    model=self.model_name,
                    latency_ms=latency_ms,
                    error_type=type(exc).__name__,
                ) from exc

        raise last_error or LLMError(
            "AI provider request failed.",
            provider=self.provider_name,
            model=self.model_name,
        )
