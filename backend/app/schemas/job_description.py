from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.pagination import PaginatedResponse


class JobDescriptionCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    raw_text: str = Field(min_length=10, max_length=50_000)
    experience_requirement: str | None = Field(default=None, max_length=120)

    @field_validator("title", "raw_text")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped


class JobDescriptionUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    raw_text: str | None = Field(default=None, min_length=10, max_length=50_000)
    experience_requirement: str | None = Field(default=None, max_length=120)

    @field_validator("title", "raw_text")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped


class SkillRequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    skill_id: uuid.UUID | None = None
    skill_name: str
    requirement_type: str
    priority: str
    evidence_text: str | None = None


class JobDescriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    company_name: str | None = None
    experience_requirement: str | None = None
    created_at: datetime


class JobDescriptionDetailResponse(JobDescriptionResponse):
    raw_text: str
    skill_requirements: list[SkillRequirementResponse] = Field(default_factory=list)


class JobDescriptionListResponse(PaginatedResponse[JobDescriptionResponse]):
    pass


class SkillGapItemResponse(BaseModel):
    skill_name: str
    normalized_name: str
    requirement_type: str
    priority: str
    evidence_text: str | None = None


class SkillGapResponse(BaseModel):
    job_description_id: uuid.UUID
    candidate_skill_count: int
    required_count: int
    preferred_count: int
    matched_skills: list[SkillGapItemResponse]
    missing_required_skills: list[SkillGapItemResponse]
    missing_preferred_skills: list[SkillGapItemResponse]
    match_percentage: float
    method: str = "keyword_baseline"
