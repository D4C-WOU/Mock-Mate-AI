from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import bindparam, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from pgvector.sqlalchemy import Vector

from app.ai.embeddings.base import EmbeddingProvider, EmbeddingResult, EmbeddingVector
from app.core.config import settings
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.observability.llm_runs import estimate_embedding_cost, record_llm_run
from app.repositories.knowledge_repository import KnowledgeRepository


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """A retrieved chunk with source metadata and a similarity score.

    Raw embedding vectors are never exposed.
    """

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    document_type: str
    source: str
    is_global: bool
    chunk_index: int
    content: str
    similarity: float | None
    keyword_score: float | None
    method: str
    metadata: dict[str, Any]


class Retriever:
    """Semantic pgvector retrieval with PostgreSQL full-text keyword fallback."""

    def __init__(
        self,
        *,
        knowledge_repository: KnowledgeRepository | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
    ) -> None:
        self.knowledge_repository = knowledge_repository or KnowledgeRepository()
        self._embedding_provider = embedding_provider
        self.top_k = top_k if top_k is not None else settings.retrieval_top_k
        self.similarity_threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.retrieval_similarity_threshold
        )

    def _get_provider(self) -> EmbeddingProvider:
        if self._embedding_provider is None:
            from app.ai.embeddings.factory import create_embedding_provider

            self._embedding_provider = create_embedding_provider()
        return self._embedding_provider

    async def embed_query(
        self,
        *,
        text: str,
        on_result: Any | None = None,
    ) -> EmbeddingVector:
        result: EmbeddingResult[EmbeddingVector] = await self._get_provider().embed_text(
            text=text,
            operation="retrieval_query",
        )
        if on_result is not None:
            try:
                on_result(result)
            except Exception:  # observability must not break retrieval
                import logging

                logging.getLogger(__name__).exception("Embedding observer failed")
        if not isinstance(result.data, EmbeddingVector):
            raise EmbeddingProviderMismatch("Embedding provider returned an unexpected result shape.")
        return result.data

    @staticmethod
    def _visible_to(user_id: uuid.UUID):
        return (KnowledgeDocument.user_id == user_id) | (KnowledgeDocument.user_id.is_(None))

    def _document_type_filter(self, document_types: list[str] | None):
        if not document_types:
            return []
        return [KnowledgeDocument.document_type.in_(document_types)]

    async def _semantic_search(
        self,
        session: AsyncSession,
        *,
        query_embedding: list[float],
        user_id: uuid.UUID,
        document_types: list[str] | None,
        top_k: int,
        threshold: float,
    ) -> list[RetrievedChunk]:
        qparam = bindparam("qvec", value=query_embedding, type_=Vector())
        distance = KnowledgeChunk.embedding.op("<=>")(qparam)
        similarity = (1 - distance).label("similarity")

        stmt = (
            select(KnowledgeChunk, KnowledgeDocument, similarity)
            .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(
                KnowledgeChunk.embedding.is_not(None),
                KnowledgeDocument.status == "completed",
                self._visible_to(user_id),
                *self._document_type_filter(document_types),
                similarity >= threshold,
            )
            .order_by(distance)
            .limit(top_k)
        )
        rows = (await session.execute(stmt)).all()
        results: list[RetrievedChunk] = []
        for chunk, document, similarity_value in rows:
            results.append(
                self._to_retrieved(
                    chunk=chunk,
                    document=document,
                    similarity=float(similarity_value),
                    keyword_score=None,
                    method="semantic",
                )
            )
        return results

    async def _keyword_search(
        self,
        session: AsyncSession,
        *,
        query_text: str,
        user_id: uuid.UUID,
        document_types: list[str] | None,
        top_k: int,
    ) -> list[RetrievedChunk]:
        document_tsv = func.to_tsvector("english", KnowledgeChunk.content)
        query_tsquery = func.plainto_tsquery("english", query_text)
        keyword_score = func.ts_rank(document_tsv, query_tsquery).label("keyword_score")

        stmt = (
            select(KnowledgeChunk, KnowledgeDocument, keyword_score)
            .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(
                KnowledgeDocument.status == "completed",
                self._visible_to(user_id),
                *self._document_type_filter(document_types),
                document_tsv.match(query_tsquery),
                keyword_score > 0,
            )
            .order_by(keyword_score.desc())
            .limit(top_k)
        )
        rows = (await session.execute(stmt)).all()
        results: list[RetrievedChunk] = []
        for chunk, document, score in rows:
            results.append(
                self._to_retrieved(
                    chunk=chunk,
                    document=document,
                    similarity=None,
                    keyword_score=float(score),
                    method="keyword",
                )
            )
        return results

    @staticmethod
    def _to_retrieved(
        *,
        chunk: KnowledgeChunk,
        document: KnowledgeDocument,
        similarity: float | None,
        keyword_score: float | None,
        method: str,
    ) -> RetrievedChunk:
        return RetrievedChunk(
            chunk_id=chunk.id,
            document_id=document.id,
            document_title=document.title,
            document_type=document.document_type,
            source=document.source,
            is_global=document.is_global,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            similarity=similarity,
            keyword_score=keyword_score,
            method=method,
            metadata=dict(chunk.chunk_metadata or {}),
        )

    async def search(
        self,
        session: AsyncSession,
        *,
        query_text: str,
        query_embedding: list[float] | None = None,
        user_id: uuid.UUID | None = None,
        document_types: list[str] | None = None,
        top_k: int | None = None,
        threshold: float | None = None,
        mode: str = "hybrid",
        record: bool = False,
        session_id: uuid.UUID | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve chunks for a query.

        ``mode``: ``semantic`` (vector only, thresholded), ``keyword`` (full-text
        only), or ``hybrid`` (semantic primary, keyword complementary/deduped).

        When ``record`` is true, a non-fatal ``LLMRun`` (operation
        ``knowledge_retrieval``) is recorded with latency, embedding usage when
        this call performed the embedding, and success/error.
        """
        if user_id is None:
            raise ValueError("user_id is required for owner-scoped retrieval.")

        started = time.perf_counter()
        embedding_results: list[EmbeddingResult] = []

        def _collect(result: EmbeddingResult) -> None:
            embedding_results.append(result)

        success = True
        error_type: str | None = None
        try:
            if mode == "semantic":
                if query_embedding is None:
                    vector = await self.embed_query(text=query_text, on_result=_collect)
                    query_embedding = vector.values
                return await self._semantic_search(
                    session,
                    query_embedding=query_embedding,
                    user_id=user_id,
                    document_types=document_types,
                    top_k=top_k or self.top_k,
                    threshold=threshold if threshold is not None else self.similarity_threshold,
                )

            if mode == "keyword":
                return await self._keyword_search(
                    session,
                    query_text=query_text,
                    user_id=user_id,
                    document_types=document_types,
                    top_k=top_k or self.top_k,
                )

            if mode != "hybrid":
                raise ValueError(f"Unknown retrieval mode: {mode!r}.")

            # Hybrid: semantic results are primary; keyword results add complementary
            # matches that semantic search may have missed (e.g. exact jargon).
            semantic = await self._semantic_search(
                session,
                query_embedding=query_embedding
                if query_embedding is not None
                else (await self.embed_query(text=query_text, on_result=_collect)).values,
                user_id=user_id,
                document_types=document_types,
                top_k=top_k or self.top_k,
                threshold=threshold if threshold is not None else self.similarity_threshold,
            )
            keyword = await self._keyword_search(
                session,
                query_text=query_text,
                user_id=user_id,
                document_types=document_types,
                top_k=top_k or self.top_k,
            )

            semantic_ids = {item.chunk_id for item in semantic}
            merged = list(semantic)
            seen = set(semantic_ids)
            for item in keyword:
                if item.chunk_id in seen:
                    continue
                seen.add(item.chunk_id)
                merged.append(item)
            return merged[: (top_k or self.top_k)]
        except Exception as exc:
            success = False
            error_type = type(exc).__name__
            raise
        finally:
            if record:
                await self._record_retrieval_run(
                    session,
                    user_id=user_id,
                    session_id=session_id,
                    started=started,
                    embedding_results=embedding_results,
                    success=success,
                    error_type=error_type,
                )

    async def _record_retrieval_run(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID | None,
        session_id: uuid.UUID | None,
        started: float,
        embedding_results: list[EmbeddingResult],
        success: bool,
        error_type: str | None,
    ) -> None:
        embedding = embedding_results[-1] if embedding_results else None
        tokens = None
        provider = "unknown"
        model = "unknown"
        cost = None
        if embedding is not None:
            provider = embedding.provider
            model = embedding.model
            tokens = embedding.usage.input_tokens
            if tokens is None:
                tokens = embedding.usage.total_tokens
            cost = estimate_embedding_cost(tokens, settings.embedding_price_per_1m_tokens)
        await record_llm_run(
            session,
            user_id=user_id,
            session_id=session_id,
            operation="knowledge_retrieval",
            provider=provider,
            model=model,
            latency_ms=int((time.perf_counter() - started) * 1000),
            input_tokens=tokens,
            output_tokens=None,
            estimated_cost=cost,
            success=success,
            error_type=error_type,
        )


class EmbeddingProviderMismatch(RuntimeError):
    """Raised when an embedding provider returns an unexpected result shape."""
