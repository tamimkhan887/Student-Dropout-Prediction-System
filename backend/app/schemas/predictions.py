from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SinglePredictionRequest(BaseModel):
    """Student feature payload validated by DropoutInferenceService."""

    id_student: int = Field(default=1, ge=1)
    course_reference: str | None = None
    features: dict[str, Any] = Field(default_factory=dict)


class PredictionDetailResponse(BaseModel):
    """Full prediction record + SHAP explanation for a single student."""

    id: str
    student_reference: str
    course_reference: str
    model_version: str
    algorithm: str = "random_forest"
    operating_threshold: float = 0.46
    predicted_probability: float = Field(..., ge=0.0, le=1.0)
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    prediction_timestamp: datetime
    top_contributing_factors: list[dict[str, Any]] = Field(default_factory=list)
    positive_risk_factors: list[dict[str, Any]] = Field(default_factory=list)
    negative_risk_factors: list[dict[str, Any]] = Field(default_factory=list)


class PredictionHistoryItem(BaseModel):
    id: str
    student_reference: str
    course_reference: str
    model_version: str
    predicted_probability: float
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    prediction_timestamp: datetime


class PredictionHistoryResponse(BaseModel):
    total: int
    page: int
    page_size: int
    available_courses: list[str]
    items: list[PredictionHistoryItem]
