from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.pagination import PaginatedResponse


class KnowledgeDocumentCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    source: str | None = Field(default=None, max_length=512)
    document_type: str = Field(default="knowledge")
    raw_text: str | None = None
    source_resume_id: uuid.UUID | None = None
    source_job_description_id: uuid.UUID | None = None
    is_global: bool = False

    @field_validator("document_type")
    @classmethod
    def validate_document_type(cls, value: str) -> str:
        allowed = {"resume", "job_description", "knowledge"}
        if value not in allowed:
            raise ValueError(f"document_type must be one of: {', '.join(sorted(allowed))}")
        return value

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be blank.")
        return stripped


class KnowledgeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None = None
    document_type: str
    title: str
    source: str
    status: str
    is_global: bool
    created_at: datetime


class KnowledgeDocumentDetailResponse(KnowledgeDocumentResponse):
    chunk_count: int = 0


class KnowledgeDocumentListResponse(PaginatedResponse[KnowledgeDocumentResponse]):
    pass


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=50)
    document_types: list[str] | None = None
    mode: str = "hybrid"

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        if value not in {"semantic", "keyword", "hybrid"}:
            raise ValueError("mode must be one of: semantic, keyword, hybrid.")
        return value


class KnowledgeSearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    document_type: str
    source: str
    is_global: bool
    chunk_index: int
    similarity: float | None = None
    keyword_score: float | None = None
    method: str
    content: str
    metadata: dict = Field(default_factory=dict)


class KnowledgeSearchResponse(BaseModel):
    query: str
    results: list[KnowledgeSearchResult]
    total: int
    insufficient_context: bool


class KnowledgeReprocessResponse(BaseModel):
    id: uuid.UUID
    status: str
    message: str
