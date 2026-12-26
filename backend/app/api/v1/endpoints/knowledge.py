from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_current_user,
    get_knowledge_service,
    get_retriever,
)
from app.ai.retrieval.retriever import Retriever
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.knowledge import (
    KnowledgeDocumentCreateRequest,
    KnowledgeDocumentDetailResponse,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentResponse,
    KnowledgeReprocessResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    KnowledgeSearchResult,
)
from app.services.knowledge_service import KnowledgeService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post(
    "/documents",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
    },
)
async def create_knowledge_document(
    payload: KnowledgeDocumentCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeDocumentResponse:
    """Create and ingest a knowledge document (resume, JD, or raw knowledge text)."""
    document_type = payload.document_type

    text: str | None = None
    source: str = payload.source or ""
    title = payload.title

    if payload.source_resume_id is not None:
        from app.services.resume_service import ResumeService

        resume_service = ResumeService()
        resume, _ = await resume_service.get_resume_detail(
            db, current_user, payload.source_resume_id
        )
        text = resume.extracted_text or ""
        document_type = "resume"
        source = source or f"resume:{resume.id}"
        title = title or resume.original_filename
    elif payload.source_job_description_id is not None:
        from app.services.job_description_service import JobDescriptionService

        job_service = JobDescriptionService()
        job = await job_service.get_job_description(
            db, current_user, payload.source_job_description_id
        )
        text = job.raw_text
        document_type = "job_description"
        source = source or f"job_description:{job.id}"
        title = title or job.title
    else:
        text = payload.raw_text
        document_type = document_type or "knowledge"
        source = source or f"knowledge:{title}"

    if not text or not text.strip():
        raise ValueError("Document text must not be empty.")

    is_global = payload.is_global
    document = await knowledge_service.ingest(
        db,
        current_user,
        document_type=document_type,
        title=title,
        source=source,
        text=text,
        is_global=is_global,
    )
    return KnowledgeDocumentResponse.model_validate(document)


@router.get(
    "/documents",
    response_model=KnowledgeDocumentListResponse,
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def list_knowledge_documents(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> KnowledgeDocumentListResponse:
    """List private knowledge documents for the authenticated user (includes global)."""
    items, total = await knowledge_service.list_documents(
        db, current_user, limit=limit, offset=offset, include_global=True
    )
    return KnowledgeDocumentListResponse(
        items=[KnowledgeDocumentResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/documents/{document_id}",
    response_model=KnowledgeDocumentDetailResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def get_knowledge_document(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeDocumentDetailResponse:
    """Fetch an accessible knowledge document (owner or global)."""
    document = await knowledge_service.get_document(db, current_user, document_id)
    from app.repositories.knowledge_repository import KnowledgeRepository

    repo = KnowledgeRepository()
    chunk_count = await repo.count_completed_chunks(db, document.id)
    response = KnowledgeDocumentDetailResponse.model_validate(document)
    response.chunk_count = chunk_count
    return response


@router.post(
    "/documents/{document_id}/reprocess",
    response_model=KnowledgeReprocessResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
    },
)
async def reprocess_knowledge_document(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeReprocessResponse:
    """Reprocess an owned knowledge document."""
    document = await knowledge_service.reprocess(db, current_user, document_id)
    return KnowledgeReprocessResponse(
        id=document.id,
        status=document.status,
        message="Document reprocessed successfully.",
    )


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
    },
)
async def delete_knowledge_document(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> Response:
    """Delete an owned (non-global) knowledge document and its chunks."""
    await knowledge_service.delete_document(db, current_user, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/search",
    response_model=KnowledgeSearchResponse,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
    },
)
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    retriever: Annotated[Retriever, Depends(get_retriever)],
) -> KnowledgeSearchResponse:
    """Semantic/keyword/hybrid search over accessible knowledge documents."""
    from app.ai.retrieval.context_builder import ContextBuilder, render_sources

    vector = None
    if payload.mode in {"semantic", "hybrid"}:
        vector = await retriever.embed_query(text=payload.query)

    results = await retriever.search(
        db,
        query_text=payload.query,
        query_embedding=vector.values if vector is not None else None,
        user_id=current_user.id,
        document_types=payload.document_types,
        top_k=payload.top_k,
        mode=payload.mode,
    )
    context = ContextBuilder().assemble(results, method=payload.mode)
    insufficient = context.insufficient

    return KnowledgeSearchResponse(
        query=payload.query,
        results=[
            KnowledgeSearchResult(
                chunk_id=uuid.UUID(item.chunk_id),
                document_id=uuid.UUID(item.document_id),
                document_title=item.document_title,
                document_type=item.document_type,
                source=item.source,
                is_global=item.is_global,
                chunk_index=item.chunk_index,
                similarity=item.similarity,
                keyword_score=item.keyword_score,
                method=item.method,
                content=item.content,
                metadata=item.metadata,
            )
            for item in context.chunks
        ],
        total=len(context.chunks),
        insufficient_context=insufficient,
    )
