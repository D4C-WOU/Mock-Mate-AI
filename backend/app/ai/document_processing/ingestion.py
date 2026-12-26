from __future__ import annotations

import hashlib
from typing import Any, Awaitable, Callable, Sequence

from app.ai.document_processing.chunker import Chunk
from app.ai.embeddings.base import (
    EmbeddingError,
    EmbeddingProvider,
    EmbeddingResult,
    EmbeddingVector,
)


def compute_content_hash(text: str) -> str:
    """Deterministic SHA-256 of normalized text, used for idempotency/reprocessing."""
    normalized = "\n".join(line.strip() for line in text.splitlines()).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


async def embed_chunks(
    *,
    chunks: Sequence[Chunk],
    embedding_provider: EmbeddingProvider,
    batch_size: int = 32,
    observer: Callable[[EmbeddingResult], Awaitable[None]] | None = None,
) -> list[EmbeddingVector]:
    """Embed chunk contents in batches, validating dimensions via the provider.

    Raises EmbeddingError if the provider returns fewer vectors than chunks or
    a dimension mismatch (the provider enforces the latter).

    ``observer``, when provided, is awaited with each batch's ``EmbeddingResult``
    for observability. It never affects control flow or results.
    """
    vectors: list[EmbeddingVector] = []
    for start in range(0, len(chunks), batch_size):
        batch = list(chunks[start : start + batch_size])
        if not batch:
            continue
        result = await embedding_provider.embed_texts(
            texts=[chunk.content for chunk in batch],
            operation="ingest_chunks",
        )
        if observer is not None:
            try:
                await observer(result)
            except Exception:
                import logging

                logging.getLogger(__name__).exception("Embedding observer failed")
        if len(result.data) != len(batch):
            raise EmbeddingError(
                f"Embedding provider returned {len(result.data)} vectors for {len(batch)} chunks.",
                provider=result.provider,
                model=result.model,
            )
        vectors.extend(result.data)
    return vectors


def build_chunk_records(
    chunks: Sequence[Chunk],
    vectors: Sequence[EmbeddingVector],
    *,
    document_id: Any,
    base_metadata: dict[str, Any] | None = None,
) -> list[tuple[str, int, list[float] | None, dict[str, Any]]]:
    """Combine chunks with vectors into repository ``replace_chunks`` tuples."""
    if len(chunks) != len(vectors):
        raise ValueError("Chunks and embedding counts must match.")
    base = dict(base_metadata or {})
    records: list[tuple[str, int, list[float] | None, dict[str, Any]]] = []
    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        metadata = dict(base)
        metadata.update(chunk.metadata or {})
        metadata["chunk_index"] = index
        records.append(
            (chunk.content, index, vector.values, metadata)
        )
    return records
