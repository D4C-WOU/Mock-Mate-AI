from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.document_processing.chunker import chunk_text
from app.ai.document_processing.ingestion import (
    build_chunk_records,
    compute_content_hash,
    embed_chunks,
)
from app.ai.embeddings.base import EmbeddingError, EmbeddingProvider
from app.core.config import settings
from app.core.exceptions import IngestionError, NotFoundError
from app.models.knowledge import DOCUMENT_STATUSES, DOCUMENT_TYPES, KnowledgeDocument
from app.models.resume import Resume
from app.models.user import User
from app.repositories.job_description_repository import JobDescriptionRepository
from app.repositories.knowledge_repository import KnowledgeRepository
from app.repositories.resume_repository import ResumeRepository


class KnowledgeService:
    """Orchestrates knowledge document ingestion, reprocessing, and lifecycle.

    Ingestion is synchronous (no distributed workers): chunk, embed in batches,
    and replace chunks atomically. Failures mark the document ``failed`` while
    leaving chunk state consistent (see the processing/failed lifecycle notes in
    the Phase 5 design). Retrieval is handled by :class:`Retriever`.
    """

    def __init__(
        self,
        *,
        knowledge_repository: KnowledgeRepository | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        resume_repository: ResumeRepository | None = None,
        job_repository: JobDescriptionRepository | None = None,
        chunk_max_tokens: int | None = None,
        chunk_overlap_tokens: int | None = None,
        embed_batch_size: int = 32,
    ) -> None:
        self.knowledge_repository = knowledge_repository or KnowledgeRepository()
        self._embedding_provider = embedding_provider
        self.resume_repository = resume_repository or ResumeRepository()
        self.job_repository = job_repository or JobDescriptionRepository()
        self.chunk_max_tokens = (
            chunk_max_tokens if chunk_max_tokens is not None else settings.chunk_max_tokens
        )
        self.chunk_overlap_tokens = (
            chunk_overlap_tokens
            if chunk_overlap_tokens is not None
            else settings.chunk_overlap_tokens
        )
        self.embed_batch_size = embed_batch_size

    def _get_provider(self) -> EmbeddingProvider:
        if self._embedding_provider is None:
            from app.ai.embeddings.factory import create_embedding_provider

            self._embedding_provider = create_embedding_provider()
        return self._embedding_provider

    async def ingest(
        self,
        session: AsyncSession,
        user: User,
        *,
        document_type: str,
        title: str,
        source: str,
        text: str,
        is_global: bool = False,
        content: str | None = None,
    ) -> KnowledgeDocument:
        """Ingest text into chunks/embeddings with idempotent reprocessing.

        - If a private document with the same (type, source) exists and its content
          hash matches and it has embeddings, it is reused (no-op).
        - If the hash differs, chunks are replaced on success; on failure the
          document is marked ``failed`` and existing chunks are not corrupted.
        - Global documents have ``user_id=None`` and are not reprocessed via this
          owner-scoped method.
        """
        if document_type not in DOCUMENT_TYPES:
            raise IngestionError(
                f"Unsupported document_type: {document_type!r}. "
                f"Choose one of: {', '.join(DOCUMENT_TYPES)}.",
                code="invalid_document_type",
            )
        if not text or not text.strip():
            raise IngestionError("Document text must not be empty.", code="empty_document_text")
        if document_type == "knowledge" and content is not None and content != text:
            raise IngestionError(
                "content must match text for knowledge documents.",
                code="invalid_document_payload",
            )
        if document_type == "knowledge":
            content = text

        content_hash = compute_content_hash(text)
        owner_id = None if is_global else user.id

        existing = (
            await self.knowledge_repository.find_by_source(
                session, document_type=document_type, source=source
            )
            if is_global
            else await self.knowledge_repository.find_by_source_for_user(
                session,
                document_type=document_type,
                source=source,
                user_id=user.id,
            )
        )

        if existing is not None and existing.content_hash == content_hash and existing.status == "completed":
            if await self.knowledge_repository.count_completed_chunks(session, existing.id) > 0:
                return existing  # idempotent no-op

        if existing is None:
            document = await self.knowledge_repository.create_document(
                session,
                user_id=owner_id,
                document_type=document_type,
                title=title,
                source=source,
                content_hash=content_hash,
                content=content,
                status="processing",
            )
            await session.commit()
        else:
            document = existing
            await self.knowledge_repository.set_processing(
                session,
                document_id=document.id,
                content_hash=content_hash,
                document_type=document_type,
                title=title,
            )
            await session.commit()

        try:
            chunks = chunk_text(
                text,
                max_tokens=self.chunk_max_tokens,
                overlap_tokens=self.chunk_overlap_tokens,
            )
            async def _record_embedding(result) -> None:
                from app.core.config import settings
                from app.observability.llm_runs import record_embedding_run

                await record_embedding_run(
                    session,
                    result=result,
                    user_id=owner_id,
                    session_id=None,
                    operation="embedding_ingest",
                    price_per_1m_tokens=settings.embedding_price_per_1m_tokens,
                )

            vectors = await embed_chunks(
                chunks=chunks,
                embedding_provider=self._get_provider(),
                batch_size=self.embed_batch_size,
                observer=_record_embedding,
            )
            records = build_chunk_records(
                chunks,
                vectors,
                document_id=document.id,
                base_metadata={
                    "document_id": str(document.id),
                    "document_type": document_type,
                    "source": source,
                    "is_global": is_global,
                },
            )
            await self.knowledge_repository.replace_chunks(
                session, document_id=document.id, chunks=records
            )
            document = await session.get(KnowledgeDocument, document.id)
            if document is None:
                raise IngestionError("Knowledge document disappeared during ingestion.", code="document_lost")
            document.status = "completed"
            document.content_hash = content_hash
            await session.commit()
        except Exception as exc:
            await session.rollback()
            document = await session.get(KnowledgeDocument, document.id)
            if document is not None:
                document.status = "failed"
                await session.commit()
            # Record the failed embedding/ingest attempt best-effort so failed
            # AI calls are visible even though ingestion is marked failed.
            try:
                from app.core.config import settings
                from app.observability.llm_runs import record_failed_llm_run

                await record_failed_llm_run(
                    session,
                    operation="embedding_ingest",
                    provider="unknown",
                    model="unknown",
                    latency_ms=None,
                    error_type=type(exc).__name__,
                    user_id=owner_id,
                    session_id=None,
                )
                await session.commit()
            except Exception:
                pass
            raise IngestionError(
                f"Document ingestion failed: {type(exc).__name__}",
                code="ingestion_failed",
                document_id=document.id,
            ) from exc

        return document

    async def reprocess(
        self,
        session: AsyncSession,
        user: User,
        document_id: uuid.UUID,
    ) -> KnowledgeDocument:
        """Re-ingest an owned private document from its source or stored content."""
        document = await self.knowledge_repository.get_by_id_for_user(
            session, document_id, user.id
        )
        if document is None:
            raise NotFoundError("Knowledge document not found.", code="knowledge_document_not_found")
        if document.is_global:
            raise IngestionError(
                "Global knowledge documents cannot be reprocessed through the owner-scoped API.",
                code="global_document_not_reprocessable",
            )

        text = await self._resolve_text(session, document)
        if not text or not text.strip():
            raise IngestionError(
                "Document has no text available for reprocessing.",
                code="document_text_unavailable",
            )

        return await self.ingest(
            session,
            user,
            document_type=document.document_type,
            title=document.title,
            source=document.source,
            text=text,
            is_global=document.is_global,
            content=document.content,
        )

    async def _resolve_text(self, session: AsyncSession, document: KnowledgeDocument) -> str | None:
        if document.content is not None:
            return document.content
        if document.document_type == "resume":
            resume_id = _uuid_from_source(document.source, "resume")
            if resume_id is None:
                return None
            resume = await self.resume_repository.get_by_id_for_user(
                session, resume_id, document.user_id
            )
            return resume.extracted_text if isinstance(resume, Resume) else None
        if document.document_type == "job_description":
            job_id = _uuid_from_source(document.source, "job_description")
            if job_id is None:
                return None
            job = await self.job_repository.get_by_id_for_user(
                session, job_id, document.user_id
            )
            return job.raw_text if job is not None else None
        return document.content

    async def get_document(
        self,
        session: AsyncSession,
        user: User,
        document_id: uuid.UUID,
    ) -> KnowledgeDocument:
        document = await self.knowledge_repository.get_by_id_for_user(
            session, document_id, user.id
        )
        if document is None:
            raise NotFoundError("Knowledge document not found.", code="knowledge_document_not_found")
        return document

    async def delete_document(self, session: AsyncSession, user: User, document_id: uuid.UUID) -> None:
        document = await self.knowledge_repository.get_by_id_for_user(
            session, document_id, user.id
        )
        if document is None:
            raise NotFoundError("Knowledge document not found.", code="knowledge_document_not_found")
        if document.is_global:
            raise IngestionError(
                "Global knowledge documents cannot be deleted through the owner-scoped API.",
                code="global_document_not_deletable",
            )
        await self.knowledge_repository.delete_document(session, document.id)
        await session.commit()

    async def list_documents(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int = 20,
        offset: int = 0,
        include_global: bool = True,
    ) -> tuple[list[KnowledgeDocument], int]:
        return await self.knowledge_repository.list_for_user(
            session,
            user.id,
            include_global=include_global,
            limit=limit,
            offset=offset,
        )


def _uuid_from_source(source: str, expected_prefix: str) -> uuid.UUID | None:
    prefix, separator, raw = source.partition(":")
    if not separator or prefix != expected_prefix:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        return None


__all__ = [
    "DOCUMENT_STATUSES",
    "KnowledgeService",
    "DOCUMENT_TYPES",
]
