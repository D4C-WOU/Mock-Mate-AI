from __future__ import annotations

import asyncio
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from app.ai.llm.base import (
    LLMConfigurationError,
    LLMError,
    LLMInvalidOutputError,
    LLMRateLimitError,
    LLMTimeoutError,
    LLMUsage,
    estimate_token_cost,
    extract_usage_metadata,
)
from app.ai.llm.factory import create_llm_provider
from app.ai.llm.providers.gemini import GeminiLLMProvider
from app.core.config import Settings


class SampleSchema(BaseModel):
    answer: str
    score: int


class _FakeRunnable:
    def __init__(self, handler: Any) -> None:
        self._handler = handler

    async def ainvoke(self, messages: Any) -> Any:
        return await self._handler(messages)


class _FakeChatClient:
    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.calls = 0

    def with_structured_output(self, _schema: Any, *, include_raw: bool = False) -> _FakeRunnable:
        assert include_raw is True

        async def _wrapped(messages: Any) -> Any:
            self.calls += 1
            return await self._handler(messages, self.calls)

        return _FakeRunnable(_wrapped)


async def test_gemini_structured_success_and_usage_extraction() -> None:
    async def handler(_messages: Any, _call: int) -> dict[str, Any]:
        raw = SimpleNamespace(usage_metadata={"input_tokens": 1000, "output_tokens": 500})
        return {
            "raw": raw,
            "parsed": SampleSchema(answer="B-tree index", score=90),
            "parsing_error": None,
        }

    provider = GeminiLLMProvider(
        api_key="test-key",
        model_name="configured-test-model",
        input_price_per_1m_tokens=1.0,
        output_price_per_1m_tokens=2.0,
        client=_FakeChatClient(handler),
    )
    result = await provider.generate_structured(
        SampleSchema,
        system_prompt="sys",
        user_prompt="user",
        operation="test_op",
    )

    assert result.provider == "gemini"
    assert result.model == "configured-test-model"
    assert result.data.answer == "B-tree index"
    assert result.usage.input_tokens == 1000
    assert result.usage.output_tokens == 500
    # (1000 * 1.0 + 500 * 2.0) / 1_000_000 = 0.002000
    assert result.estimated_cost == Decimal("0.002000")


async def test_gemini_invalid_structured_output_retries_and_raises() -> None:
    async def handler(_messages: Any, _call: int) -> dict[str, Any]:
        return {
            "raw": SimpleNamespace(),
            "parsed": None,
            "parsing_error": ValueError("bad json"),
        }

    client = _FakeChatClient(handler)
    provider = GeminiLLMProvider(
        api_key="test-key",
        model_name="test-model",
        max_retries=1,
        client=client,
    )
    with pytest.raises(LLMInvalidOutputError):
        await provider.generate_structured(
            SampleSchema,
            system_prompt="sys",
            user_prompt="user",
            operation="test_op",
        )
    assert client.calls == 2


async def test_gemini_timeout_raises_timeout_error() -> None:
    async def handler(_messages: Any, _call: int) -> dict[str, Any]:
        await asyncio.sleep(0.2)
        return {"parsed": SampleSchema(answer="late", score=1)}

    provider = GeminiLLMProvider(
        api_key="test-key",
        model_name="test-model",
        timeout_seconds=0.02,
        max_retries=0,
        client=_FakeChatClient(handler),
    )
    with pytest.raises(LLMTimeoutError) as exc_info:
        await provider.generate_structured(
            SampleSchema,
            system_prompt="sys",
            user_prompt="user",
            operation="test_op",
        )
    assert exc_info.value.error_type == "timeout"


async def test_gemini_rate_limit_mapped() -> None:
    class ResourceExhausted(Exception):
        pass

    async def handler(_messages: Any, _call: int) -> dict[str, Any]:
        raise ResourceExhausted("429 quota exceeded")

    provider = GeminiLLMProvider(
        api_key="test-key",
        model_name="test-model",
        max_retries=0,
        client=_FakeChatClient(handler),
    )
    with pytest.raises(LLMRateLimitError) as exc_info:
        await provider.generate_structured(
            SampleSchema,
            system_prompt="sys",
            user_prompt="user",
            operation="test_op",
        )
    assert exc_info.value.status_code == 429


async def test_gemini_generic_failure_mapped() -> None:
    async def handler(_messages: Any, _call: int) -> dict[str, Any]:
        raise RuntimeError("network reset")

    provider = GeminiLLMProvider(
        api_key="test-key",
        model_name="test-model",
        max_retries=0,
        client=_FakeChatClient(handler),
    )
    with pytest.raises(LLMError) as exc_info:
        await provider.generate_structured(
            SampleSchema,
            system_prompt="sys",
            user_prompt="user",
            operation="test_op",
        )
    assert exc_info.value.error_type == "RuntimeError"


def test_configuration_errors_when_key_or_model_missing() -> None:
    with pytest.raises(LLMConfigurationError, match="GEMINI_API_KEY"):
        create_llm_provider(Settings(_env_file=None, gemini_api_key=None, gemini_model="m"))

    with pytest.raises(LLMConfigurationError, match="GEMINI_MODEL"):
        create_llm_provider(Settings(_env_file=None, gemini_api_key="k", gemini_model=None))

    with pytest.raises(LLMConfigurationError, match="Unsupported LLM_PROVIDER"):
        create_llm_provider(Settings(_env_file=None, llm_provider="unknown"))


def test_usage_and_cost_never_fabricated_when_missing() -> None:
    usage = extract_usage_metadata(SimpleNamespace())
    assert usage == LLMUsage(input_tokens=None, output_tokens=None)
    assert (
        estimate_token_cost(
            usage,
            input_price_per_1m_tokens=1.0,
            output_price_per_1m_tokens=2.0,
        )
        is None
    )
    assert (
        estimate_token_cost(
            LLMUsage(input_tokens=100, output_tokens=50),
            input_price_per_1m_tokens=None,
            output_price_per_1m_tokens=None,
        )
        is None
    )
