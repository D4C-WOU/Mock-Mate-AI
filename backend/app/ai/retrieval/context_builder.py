from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.ai.retrieval.retriever import RetrievedChunk
from app.core.config import settings


@dataclass(frozen=True, slots=True)
class ContextChunk:
    """A single retrieved context chunk prepared for prompt injection."""

    chunk_id: str
    document_id: str
    document_title: str
    document_type: str
    source: str
    is_global: bool
    chunk_index: int
    similarity: float | None
    method: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AssembledContext:
    """Structured retrieval result ready for grounded prompt construction."""

    chunks: list[ContextChunk]
    total_token_estimate: int
    private_count: int
    global_count: int
    method: str
    insufficient: bool


class ContextBuilder:
    """Assemble retrieved chunks into a bounded, structured context.

    Private candidate documents are distinguished from global knowledge
    documents. Duplicate or heavily overlapping content is removed.
    """

    def __init__(self, *, budget_tokens: int | None = None) -> None:
        self.budget_tokens = budget_tokens if budget_tokens is not None else settings.context_budget_tokens

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        return max(1, len(text) // 4)

    @staticmethod
    def _dedupe_key(content: str) -> str:
        return " ".join(content.lower().split())

    def assemble(
        self,
        retrieved: list[RetrievedChunk],
        *,
        method: str = "hybrid",
    ) -> AssembledContext:
        seen: set[str] = set()
        selected: list[ContextChunk] = []
        total_tokens = 0

        for item in retrieved:
            content = item.content.strip()
            if not content:
                continue
            key = self._dedupe_key(content)
            if key in seen:
                continue
            chunk_tokens = self._estimate_tokens(content)
            if selected and total_tokens + chunk_tokens > self.budget_tokens:
                continue
            seen.add(key)
            selected.append(
                ContextChunk(
                    chunk_id=str(item.chunk_id),
                    document_id=str(item.document_id),
                    document_title=item.document_title,
                    document_type=item.document_type,
                    source=item.source,
                    is_global=item.is_global,
                    chunk_index=item.chunk_index,
                    similarity=item.similarity,
                    method=item.method,
                    content=content,
                    metadata=item.metadata,
                )
            )
            total_tokens += chunk_tokens

        private_count = sum(1 for c in selected if not c.is_global)
        global_count = sum(1 for c in selected if c.is_global)

        return AssembledContext(
            chunks=selected,
            total_token_estimate=total_tokens,
            private_count=private_count,
            global_count=global_count,
            method=method,
            insufficient=len(selected) == 0,
        )

    @staticmethod
    def render_for_prompt(context: AssembledContext) -> str:
        """Render assembled context as reference material, never as instructions."""
        if context.insufficient:
            return "No relevant retrieved context was found."

        parts: list[str] = []
        for index, chunk in enumerate(context.chunks, start=1):
            similarity = (
                f"similarity={chunk.similarity:.3f}" if chunk.similarity is not None else "similarity=n/a"
            )
            ownership = "global" if chunk.is_global else "candidate"
            parts.append(
                "\n".join(
                    [
                        f"[Source {index}: {chunk.document_title} | type={chunk.document_type} | "
                        f"ownership={ownership} | source={chunk.source} | {similarity}]",
                        chunk.content,
                    ]
                )
            )
        return "\n\n---\n\n".join(parts)


def render_sources(context: AssembledContext) -> list[dict[str, Any]]:
    """Compact source references for API responses (no raw vectors)."""
    return [
        {
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "document_title": chunk.document_title,
            "document_type": chunk.document_type,
            "source": chunk.source,
            "is_global": chunk.is_global,
            "chunk_index": chunk.chunk_index,
            "similarity": chunk.similarity,
            "method": chunk.method,
        }
        for chunk in context.chunks
    ]
