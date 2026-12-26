"""LLM/embedding observability.

A single recording path that writes ``LLMRun`` rows. Recording is strictly
best-effort: it is isolated in a savepoint so a failure can never corrupt the
surrounding business transaction, and failures are logged but not re-raised.

Missing token counts and costs are represented as ``None``. We never invent
usage or provider-reported cost. Estimated cost is distinct from actual cost
(the column is named ``estimated_cost`` and is only computed when a price is
configured and token counts are known).
"""

from __future__ import annotations

import logging
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.base import EmbeddingResult
from app.models.llm_run import LLMRun

logger = logging.getLogger(__name__)

_SIX_PLACES = Decimal("0.000001")


def estimate_embedding_cost(
    total_tokens: int | None,
    price_per_1m_tokens: float | None,
) -> Decimal | None:
    """Estimated embedding cost in USD, or ``None`` if it cannot be computed.

    Returns ``None`` (not zero) when tokens or price are missing, so "unknown"
    is never conflated with "free".
    """
    if total_tokens is None or price_per_1m_tokens is None:
        return None
    if total_tokens <= 0:
        return None
    cost = Decimal(total_tokens) * Decimal(str(price_per_1m_tokens)) / Decimal("1000000")
    return cost.quantize(_SIX_PLACES, rounding=ROUND_HALF_UP)


def embedding_llm_run_kwargs(
    result: EmbeddingResult,
    *,
    operation: str,
    price_per_1m_tokens: float | None = None,
) -> dict[str, Any]:
    """Map an ``EmbeddingResult`` to ``LLMRun`` field values.

    Embeddings have no completion tokens; ``output_tokens`` stays ``None``.
    Token usage is taken from the provider when available and never fabricated.
    """
    tokens = result.usage.input_tokens
    if tokens is None:
        tokens = result.usage.total_tokens
    cost = estimate_embedding_cost(tokens, price_per_1m_tokens)
    return {
        "operation": operation,
        "provider": result.provider,
        "model": result.model,
        "latency_ms": result.latency_ms,
        "input_tokens": tokens,
        "output_tokens": None,
        "estimated_cost": cost,
        "success": True,
        "error_type": None,
    }


async def record_llm_run(
    session: AsyncSession,
    **fields: Any,
) -> LLMRun | None:
    """Record an ``LLMRun`` best-effort, isolated in a savepoint.

    Never raises. On failure the savepoint is rolled back (the business
    transaction remains usable) and the error is logged.
    """
    run = LLMRun(
        user_id=fields.get("user_id"),
        session_id=fields.get("session_id"),
        operation=fields.get("operation", "unknown"),
        provider=fields.get("provider", "unknown"),
        model=fields.get("model", "unknown"),
        latency_ms=fields.get("latency_ms"),
        input_tokens=fields.get("input_tokens"),
        output_tokens=fields.get("output_tokens"),
        estimated_cost=fields.get("estimated_cost"),
        success=bool(fields.get("success", True)),
        error_type=fields.get("error_type"),
    )
    session.add(run)
    try:
        async with session.begin_nested():
            await session.flush()
    except Exception:  # pragma: no cover - defensive; observability must not fail requests
        logger.exception(
            "Failed to record LLMRun operation=%s provider=%s model=%s success=%s",
            run.operation,
            run.provider,
            run.model,
            run.success,
        )
        return None
    return run


async def record_embedding_run(
    session: AsyncSession,
    *,
    result: EmbeddingResult,
    user_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    operation: str = "embedding",
    price_per_1m_tokens: float | None = None,
) -> None:
    """Record an embedding operation from an ``EmbeddingResult``."""
    fields = embedding_llm_run_kwargs(
        result,
        operation=operation,
        price_per_1m_tokens=price_per_1m_tokens,
    )
    fields.update({"user_id": user_id, "session_id": session_id})
    await record_llm_run(session, **fields)


async def record_failed_llm_run(
    session: AsyncSession,
    *,
    operation: str,
    provider: str,
    model: str,
    latency_ms: int | None,
    error_type: str,
    user_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
) -> None:
    """Record a failed LLM/embedding call (no tokens or cost)."""
    await record_llm_run(
        session,
        user_id=user_id,
        session_id=session_id,
        operation=operation,
        provider=provider,
        model=model,
        latency_ms=latency_ms,
        input_tokens=None,
        output_tokens=None,
        estimated_cost=None,
        success=False,
        error_type=error_type,
    )