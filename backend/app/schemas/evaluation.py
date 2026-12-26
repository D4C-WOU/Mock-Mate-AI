from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    answer_id: uuid.UUID
    correctness_score: Decimal
    conceptual_understanding_score: Decimal
    completeness_score: Decimal
    depth_score: Decimal
    communication_score: Decimal
    overall_score: Decimal
    strengths: list[Any] = Field(default_factory=list)
    missing_concepts: list[Any] = Field(default_factory=list)
    incorrect_statements: list[Any] = Field(default_factory=list)
    evidence: list[Any] = Field(default_factory=list)
    ideal_answer: str | None = None
    follow_up_recommended: bool
    model_name: str
    created_at: datetime
