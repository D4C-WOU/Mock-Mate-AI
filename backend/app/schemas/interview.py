from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai.guardrails.interview_guard import normalize_difficulty, validate_category
from app.schemas.evaluation import EvaluationResponse
from app.utils.pagination import PaginatedResponse


class InterviewStartRequest(BaseModel):
    resume_id: uuid.UUID | None = None
    job_description_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    category: str
    difficulty: str = "intermediate"
    max_questions: int | None = Field(default=None, ge=1, le=20)

    @field_validator("category")
    @classmethod
    def check_category(cls, value: str) -> str:
        return validate_category(value)

    @field_validator("difficulty")
    @classmethod
    def check_difficulty(cls, value: str) -> str:
        return normalize_difficulty(value)


class InterviewAnswerSubmitRequest(BaseModel):
    question_id: uuid.UUID | None = None
    answer_text: str = Field(min_length=1, max_length=10_000)

    @field_validator("answer_text")
    @classmethod
    def strip_answer(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("answer_text must not be blank.")
        return stripped


class InterviewQuestionResponse(BaseModel):
    """Candidate-safe question view; excludes internal expected_concepts/evaluation_criteria."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    sequence_number: int
    question_text: str
    topic: str
    skill_id: uuid.UUID | None = None
    difficulty: str
    question_type: str
    is_follow_up: bool
    parent_question_id: uuid.UUID | None = None


class InterviewAnswerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    question_id: uuid.UUID
    answer_text: str
    submitted_at: datetime


class InterviewSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resume_id: uuid.UUID | None = None
    job_description_id: uuid.UUID | None = None
    title: str
    category: str
    difficulty: str
    status: str
    current_question_index: int
    max_questions: int
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class InterviewDetailResponse(InterviewSessionResponse):
    questions_answered: int
    current_question: InterviewQuestionResponse | None = None
    questions: list[InterviewQuestionResponse] = Field(default_factory=list)
    answers: list[InterviewAnswerResponse] = Field(default_factory=list)
    has_report: bool = False


class InterviewListResponse(PaginatedResponse[InterviewSessionResponse]):
    pass


class InterviewReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    overall_score: Decimal
    topic_performance: dict[str, Any] = Field(default_factory=dict)
    strengths: list[Any] = Field(default_factory=list)
    weak_areas: list[Any] = Field(default_factory=list)
    missed_concepts: list[Any] = Field(default_factory=list)
    study_plan: list[Any] = Field(default_factory=list)
    generated_at: datetime


class InterviewAnswerProgressionResponse(BaseModel):
    answer: InterviewAnswerResponse
    evaluation: EvaluationResponse
    action: str
    decision_reason: str
    interview_status: str
    next_question: InterviewQuestionResponse | None = None
    report: InterviewReportResponse | None = None
