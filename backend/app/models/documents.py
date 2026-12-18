from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserDocument(BaseModel):
    """MongoDB document schema for the `users` collection."""

    user_id: str = Field(..., min_length=1, max_length=128)
    name: str = Field(..., min_length=1, max_length=200)
    email: str = Field(..., min_length=3, max_length=254)
    password_hash: str = Field(..., min_length=1)
    role: Literal["Admin", "Academic Staff"] = "Academic Staff"
    account_status: Literal["active", "inactive", "suspended"] = "active"
    created_at: datetime = Field(default_factory=utc_now)


class UploadDocument(BaseModel):
    """MongoDB document schema for the `uploads` collection."""

    uploader: str = Field(..., min_length=1, max_length=128)
    original_filename: str = Field(..., min_length=1, max_length=255)
    upload_timestamp: datetime = Field(default_factory=utc_now)
    validation_status: Literal["pending", "valid", "invalid", "failed"] = "pending"
    processing_summary: dict[str, Any] = Field(default_factory=dict)


class PredictionDocument(BaseModel):
    """MongoDB document schema for the `predictions` collection.

    Stores non-sensitive student/course references and model outputs only.
    """

    student_reference: str = Field(..., min_length=1, max_length=128)
    course_reference: str = Field(..., min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    upload_id: str | None = Field(default=None, max_length=128)
    model_version: str = Field(..., min_length=1, max_length=64)
    predicted_probability: float = Field(..., ge=0.0, le=1.0)
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    prediction_timestamp: datetime = Field(default_factory=utc_now)
    summary_metrics: dict[str, float] | None = Field(default=None)


class ExplanationDocument(BaseModel):
    """MongoDB document schema for the `explanations` collection."""

    prediction_reference: str = Field(..., min_length=1, max_length=128)
    feature_contributions: list[dict[str, Any]] = Field(default_factory=list)
    explanation_metadata: dict[str, Any] = Field(default_factory=dict)


class AuditLogDocument(BaseModel):
    """MongoDB document schema for the `audit_logs` collection."""

    user_action: str = Field(..., min_length=1, max_length=128)
    timestamp: datetime = Field(default_factory=utc_now)
    relevant_record_reference: str = Field(..., min_length=1, max_length=256)
    actor_id: str | None = Field(default=None, max_length=128)
