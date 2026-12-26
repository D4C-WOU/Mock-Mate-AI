from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument


class KnowledgeRepository:
    """Owner-scoped async data access for knowledge documents and chunks."""

    @staticmethod
    def _visible_to(user_id: uuid.UUID):
        # A document is visible when owned by the user or when it is global (no owner).
        return (KnowledgeDocument.user_id == user_id) | (KnowledgeDocument.user_id.is_(None))

    async def create_document(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID | None,
        document_type: str,
        title: str,
        source: str,
        content_hash: str,
        content: str | None = None,
        status: str = "pending",
    ) -> KnowledgeDocument:
        document = KnowledgeDocument(
            user_id=user_id,
            document_type=document_type,
            title=title,
            source=source,
            content=content,
            content_hash=content_hash,
            status=status,
        )
        session.add(document)
        await session.flush()
        return document

    async def get_by_id_for_user(
        self,
        session: AsyncSession,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> KnowledgeDocument | None:
        """Return a private document owned by the user or a global document."""
        stmt = select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            self._visible_to(user_id),
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def get_by_source_for_user(
        self,
        session: AsyncSession,
        *,
        document_type: str,
        source: str,
        user_id: uuid.UUID,
    ) -> KnowledgeDocument | None:
        """Find a private document for the same user/source/type (idempotency)."""
        stmt = select(KnowledgeDocument).where(
            KnowledgeDocument.document_type == document_type,
            KnowledgeDocument.source == source,
            KnowledgeDocument.user_id == user_id,
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def find_by_source(
        self,
        session: AsyncSession,
        *,
        document_type: str,
        source: str,
    ) -> KnowledgeDocument | None:
        """Find a document by type/source regardless of ownership (system reuse)."""
        stmt = select(KnowledgeDocument).where(
            KnowledgeDocument.document_type == document_type,
            KnowledgeDocument.source == source,
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        *,
        include_global: bool = True,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[KnowledgeDocument], int]:
        if include_global:
            owner_filter = self._visible_to(user_id)
        else:
            owner_filter = KnowledgeDocument.user_id == user_id

        count_stmt = (
            select(func.count())
            .select_from(KnowledgeDocument)
            .where(owner_filter)
        )
        total = int((await session.execute(count_stmt)).scalar_one())

        stmt = (
            select(KnowledgeDocument)
            .where(owner_filter)
            .order_by(KnowledgeDocument.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await session.execute(stmt)).scalars().all())
        return items, total

    async def replace_chunks(
        self,
        session: AsyncSession,
        *,
        document_id: uuid.UUID,
        chunks: list[tuple[str, int, list[float] | None, dict[str, Any]]],
    ) -> None:
        """Atomically replace all chunks for a document.

        Existing chunks are deleted and the supplied (content, chunk_index,
        embedding, metadata) tuples are inserted in a single flush, so a failure
        rolls back to the previous consistent state.
        """
        await session.execute(
            KnowledgeChunk.__table__.delete().where(KnowledgeChunk.document_id == document_id)
        )
        for content, chunk_index, embedding, metadata in chunks:
            session.add(
                KnowledgeChunk(
                    document_id=document_id,
                    chunk_index=chunk_index,
                    content=content,
                    embedding=embedding,
                    chunk_metadata=metadata,
                )
            )
        await session.flush()

    async def set_status(
        self,
        session: AsyncSession,
        document_id: uuid.UUID,
        status: str,
    ) -> None:
        document = await session.get(KnowledgeDocument, document_id)
        if document is None:
            return
        document.status = status
        await session.flush()

    async def set_processing(
        self,
        session: AsyncSession,
        *,
        document_id: uuid.UUID,
        content_hash: str,
        document_type: str,
        title: str,
    ) -> None:
        document = await session.get(KnowledgeDocument, document_id)
        if document is None:
            return
        document.status = "processing"
        document.content_hash = content_hash
        document.document_type = document_type
        document.title = title
        await session.flush()

    async def delete_document(self, session: AsyncSession, document_id: uuid.UUID) -> None:
        document = await session.get(KnowledgeDocument, document_id)
        if document is None:
            return
        await session.delete(document)
        await session.flush()

    async def count_completed_chunks(self, session: AsyncSession, document_id: uuid.UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(KnowledgeChunk)
            .where(
                KnowledgeChunk.document_id == document_id,
                KnowledgeChunk.embedding.is_not(None),
            )
        )
        return int((await session.execute(stmt)).scalar_one())
