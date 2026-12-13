from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class RiskCountItem(BaseModel):
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    count: int
    percentage: float


class ProbabilityBinItem(BaseModel):
    bin_label: str
    count: int


class CourseRiskComparisonItem(BaseModel):
    course_reference: str
    total: int
    low_risk: int
    medium_risk: int
    high_risk: int
    avg_probability: float


class TierMetricSummary(BaseModel):
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    record_count: int
    avg_total_clicks: float | None = None
    avg_active_days: float | None = None
    avg_mean_score: float | None = None
    avg_completion_rate: float | None = None


class RecentPredictionItem(BaseModel):
    id: str
    student_reference: str
    course_reference: str
    model_version: str
    predicted_probability: float
    risk_category: Literal["Low Risk", "Medium Risk", "High Risk"]
    prediction_timestamp: datetime


class DashboardSummaryResponse(BaseModel):
    total_analyzed: int = Field(..., ge=0)
    high_risk_count: int = Field(..., ge=0)
    medium_risk_count: int = Field(..., ge=0)
    low_risk_count: int = Field(..., ge=0)
    avg_withdrawal_probability: float | None = None
    risk_distribution: list[RiskCountItem]
    probability_histogram: list[ProbabilityBinItem]
    course_comparison: list[CourseRiskComparisonItem]
    tier_metrics: list[TierMetricSummary]
    engagement_summary: dict[str, float | int | None]
    assessment_summary: dict[str, float | int | None]
    recent_predictions: list[RecentPredictionItem]
    available_courses: list[str]
