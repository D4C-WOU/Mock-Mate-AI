from __future__ import annotations

import asyncio
import time
from typing import Any

from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.ai.embeddings.base import (
    EmbeddingConfigurationError,
    EmbeddingError,
    EmbeddingInvalidDimensionError,
    EmbeddingRateLimitError,
    EmbeddingResult,
    EmbeddingTimeoutError,
    EmbeddingUsage,
    EmbeddingVector,
)
from app.core.config import Settings, settings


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


class GeminiEmbeddingProvider:
    """Google Gemini text-embedding adapter built on langchain-google-genai.

    Uses the text-only ``gemini-embedding-001`` model by default. Output
    dimensionality is pinned to the configured application dimension so that
    stored vectors are never silently mixed across models or dimensions.
    """

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str | None,
        model_name: str | None,
        dimension: int,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        client: Any | None = None,
    ) -> None:
        if not dimension or dimension <= 0:
            raise EmbeddingConfigurationError(
                "EMBEDDING_DIMENSION must be a positive integer.",
                provider=self.provider_name,
                model=model_name or "unconfigured",
            )

        if client is None:
            if not api_key:
                raise EmbeddingConfigurationError(
                    "GEMINI_API_KEY is not configured. Set it in backend/.env.",
                    provider=self.provider_name,
                    model=model_name or "unconfigured",
                )
            if not model_name:
                raise EmbeddingConfigurationError(
                    "GEMINI_EMBEDDING_MODEL is not configured. Set a currently supported "
                    "Gemini embedding model identifier in backend/.env.",
                    provider=self.provider_name,
                    model="unconfigured",
                )

        self.api_key = api_key
        self.model_name = model_name or "unconfigured"
        self.dimension = int(dimension)
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(0, max_retries)
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        return GoogleGenerativeAIEmbeddings(
            model=self.model_name,
            google_api_key=self.api_key,
            output_dimensionality=self.dimension,
        )

    async def _embed_batch(self, client: Any, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts, running the synchronous client off the event loop."""

        def _call() -> list[list[float]]:
            return client.embed_documents(texts)

        return await asyncio.to_thread(_call)

    async def embed_texts(
        self,
        *,
        texts: list[str],
        operation: str,
    ) -> EmbeddingResult[list[EmbeddingVector]]:
        if not texts:
            return EmbeddingResult(
                data=[],
                provider=self.provider_name,
                model=self.model_name,
                dimension=self.dimension,
                latency_ms=0,
                usage=EmbeddingUsage(),
            )

        cleaned = [text for text in texts if text and text.strip()]
        if not cleaned:
            return EmbeddingResult(
                data=[],
                provider=self.provider_name,
                model=self.model_name,
                dimension=self.dimension,
                latency_ms=0,
                usage=EmbeddingUsage(),
            )

        client = self._get_client()
        start = time.perf_counter()
        last_error: EmbeddingError | None = None

        for attempt in range(self.max_retries + 1):
            try:
                vectors = await asyncio.wait_for(
                    self._embed_batch(client, cleaned),
                    timeout=self.timeout_seconds,
                )
                latency_ms = int((time.perf_counter() - start) * 1000)

                results: list[EmbeddingVector] = []
                for vector in vectors:
                    if len(vector) != self.dimension:
                        raise EmbeddingInvalidDimensionError(
                            f"Embedding dimension mismatch: expected {self.dimension}, "
                            f"got {len(vector)}.",
                            provider=self.provider_name,
                            model=self.model_name,
                            expected_dimension=self.dimension,
                            actual_dimension=len(vector),
                        )
                    results.append(EmbeddingVector(values=[float(v) for v in vector], dimension=self.dimension))

                return EmbeddingResult(
                    data=results,
                    provider=self.provider_name,
                    model=self.model_name,
                    dimension=self.dimension,
                    latency_ms=latency_ms,
                    usage=EmbeddingUsage(total_tokens=None, input_tokens=None),
                )
            except EmbeddingInvalidDimensionError:
                raise
            except TimeoutError as exc:
                latency_ms = int((time.perf_counter() - start) * 1000)
                last_error = EmbeddingTimeoutError(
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
                    raise EmbeddingRateLimitError(
                        provider=self.provider_name,
                        model=self.model_name,
                        latency_ms=latency_ms,
                    ) from exc
                raise EmbeddingError(
                    f"Embedding provider request failed: {type(exc).__name__}",
                    provider=self.provider_name,
                    model=self.model_name,
                    latency_ms=latency_ms,
                    error_type=type(exc).__name__,
                ) from exc

        raise last_error or EmbeddingError(
            "Embedding provider request failed.",
            provider=self.provider_name,
            model=self.model_name,
        )

    async def embed_text(
        self,
        *,
        text: str,
        operation: str,
    ) -> EmbeddingResult[EmbeddingVector]:
        result = await self.embed_texts(texts=[text] if text and text.strip() else [], operation=operation)
        if not result.data:
            return EmbeddingResult(
                data=EmbeddingVector(values=[0.0] * self.dimension, dimension=self.dimension),
                provider=self.provider_name,
                model=self.model_name,
                dimension=self.dimension,
                latency_ms=result.latency_ms,
                usage=result.usage,
            )
        return EmbeddingResult(
            data=result.data[0],
            provider=result.provider,
            model=result.model,
            dimension=result.dimension,
            latency_ms=result.latency_ms,
            usage=result.usage,
        )


def create_embedding_provider(cfg: Settings | None = None) -> GeminiEmbeddingProvider:
    """Centralized embedding provider factory driven by environment configuration."""
    active_settings = cfg or settings
    provider = active_settings.embedding_provider.strip().lower()

    if provider != "gemini":
        raise EmbeddingConfigurationError(
            f"Unsupported EMBEDDING_PROVIDER: {active_settings.embedding_provider!r}. "
            "Supported: 'gemini'.",
            provider=provider,
        )

    return GeminiEmbeddingProvider(
        api_key=active_settings.gemini_api_key,
        model_name=active_settings.gemini_embedding_model,
        dimension=active_settings.embedding_dimension,
        timeout_seconds=active_settings.embedding_timeout_seconds,
        max_retries=active_settings.embedding_max_retries,
    )
