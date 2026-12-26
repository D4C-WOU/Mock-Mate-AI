from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_run import LLMRun


class LLMRunRepository:
    """Async repository for recording LLM invocation observability metrics."""

    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID | None,
        session_id: uuid.UUID | None,
        operation: str,
        provider: str,
        model: str,
        latency_ms: int | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        estimated_cost: Decimal | None = None,
        success: bool = True,
        error_type: str | None = None,
    ) -> LLMRun:
        run = LLMRun(
            user_id=user_id,
            session_id=session_id,
            operation=operation,
            provider=provider,
            model=model,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost=estimated_cost,
            success=success,
            error_type=error_type,
        )
        session.add(run)
        await session.flush()
        return run
