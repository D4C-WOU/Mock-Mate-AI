from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.utils.pagination import PaginatedResponse


class SkillSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    normalized_name: str
    category: str | None = None


class CandidateSkillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    skill_id: uuid.UUID
    skill: SkillSummaryResponse
    evidence_text: str | None = None
    proficiency_estimate: str | None = None
    evidence_status: str
    source_resume_id: uuid.UUID | None = None


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    storage_key: str
    file_type: str
    file_size: int
    parse_status: str
    uploaded_at: datetime


class ResumeDetailResponse(ResumeResponse):
    extracted_text: str | None = None
    extracted_skills: list[CandidateSkillResponse] = []


class ResumeListResponse(PaginatedResponse[ResumeResponse]):
    pass
