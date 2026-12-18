from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class RowValidationError(BaseModel):
    row_number: int = Field(..., ge=1)
    student_reference: str | None = None
    course_reference: str | None = None
    errors: list[str]


class UploadProcessingSummary(BaseModel):
    total_rows: int = Field(..., ge=0)
    accepted_rows: int = Field(..., ge=0)
    rejected_rows: int = Field(..., ge=0)
    missing_columns: list[str] = Field(default_factory=list)
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    row_errors: list[RowValidationError] = Field(default_factory=list)
    prediction_ids: list[str] = Field(default_factory=list)


class UploadResponse(BaseModel):
    id: str
    uploader: str
    original_filename: str
    upload_timestamp: datetime
    validation_status: Literal["pending", "valid", "invalid", "failed"]
    processing_summary: dict[str, Any]


class UploadPredictionResultItem(BaseModel):
    id: str
    student_reference: str
    course_reference: str
    model_version: str
    predicted_probability: float
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    prediction_timestamp: datetime
    top_contributing_factors: list[dict[str, Any]] = Field(default_factory=list)


class UploadResultsResponse(BaseModel):
    upload_id: str
    total: int
    page: int
    page_size: int
    items: list[UploadPredictionResultItem]


class UploadListResponse(BaseModel):
    total: int
    items: list[UploadResponse]
