from __future__ import annotations

from collections import defaultdict
from datetime import datetime, time, timezone
from typing import Any

from pymongo import DESCENDING
from pymongo.errors import PyMongoError

from app.core.logging import get_logger
from app.database.connection import (
    COLLECTION_PREDICTIONS,
    DatabaseError,
    MongoDatabaseManager,
)
from app.schemas.dashboard import (
    CourseRiskComparisonItem,
    DashboardSummaryResponse,
    ProbabilityBinItem,
    RecentPredictionItem,
    RiskCountItem,
    TierMetricSummary,
)
from app.services.upload_service import build_upload_filter_clause

logger = get_logger(__name__)

RISK_ORDER = ("Low Risk", "Medium Risk", "High Risk")


def _safe_mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


async def build_dashboard_summary(
    db_manager: MongoDatabaseManager,
    owner_id: str | None = None,
    course_reference: str | None = None,
    upload_id: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> DashboardSummaryResponse:
    """Compute dashboard KPIs, distributions, and recent activity from MongoDB records."""
    collection = db_manager.get_collection(COLLECTION_PREDICTIONS)

    query: dict[str, Any] = {}
    if owner_id is not None:
        query["owner_id"] = owner_id
    upload_clause: dict[str, Any] = {}
    if upload_id:
        upload_clause = await build_upload_filter_clause(db_manager, owner_id, upload_id)
        query.update(upload_clause)
    if course_reference:
        query["course_reference"] = course_reference

    if start_date is not None or end_date is not None:
        ts_filter: dict[str, Any] = {}
        if start_date is not None:
            dt_start = datetime.combine(start_date.date(), time.min, tzinfo=timezone.utc)
            ts_filter["$gte"] = dt_start
        if end_date is not None:
            dt_end = datetime.combine(end_date.date(), time.max, tzinfo=timezone.utc)
            ts_filter["$lte"] = dt_end
        query["prediction_timestamp"] = ts_filter

    try:
        distinct_filter: dict[str, Any] = {}
        if owner_id is not None:
            distinct_filter["owner_id"] = owner_id
        if upload_clause:
            distinct_filter.update(upload_clause)
        available_courses_raw = await collection.distinct("course_reference", distinct_filter)
        available_courses = sorted(str(c) for c in available_courses_raw if c)
        docs = await collection.find(query).sort("prediction_timestamp", DESCENDING).to_list(
            length=None
        )
    except PyMongoError as exc:
        logger.error("Dashboard MongoDB query failed", extra={"extra_data": {"error": str(exc)}})
        raise DatabaseError("Failed to load dashboard summary from database.") from exc

    total = len(docs)
    risk_counts: dict[str, int] = {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0}
    probs: list[float] = []

    bins = [0] * 10
    course_buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"total": 0, "low": 0, "medium": 0, "high": 0, "probs": []}
    )
    tier_buckets: dict[str, dict[str, list[float]]] = {
        tier: {"clicks": [], "active_days": [], "score": [], "completion": []}
        for tier in RISK_ORDER
    }

    all_clicks: list[float] = []
    all_active_days: list[float] = []
    all_scores: list[float] = []
    all_completions: list[float] = []

    for doc in docs:
        tier = str(doc.get("risk_category", "Low Risk"))
        if tier in risk_counts:
            risk_counts[tier] += 1

        prob = float(doc.get("predicted_probability", 0.0))
        probs.append(prob)

        bin_idx = min(9, max(0, int(prob * 10)))
        bins[bin_idx] += 1

        course = str(doc.get("course_reference", "Unknown"))
        cb = course_buckets[course]
        cb["total"] += 1
        cb["probs"].append(prob)
        if tier == "Low Risk":
            cb["low"] += 1
        elif tier == "Medium Risk":
            cb["medium"] += 1
        elif tier == "High Risk":
            cb["high"] += 1

        metrics = doc.get("summary_metrics")
        if isinstance(metrics, dict) and tier in tier_buckets:
            if metrics.get("total_clicks") is not None:
                val = float(metrics["total_clicks"])
                tier_buckets[tier]["clicks"].append(val)
                all_clicks.append(val)
            if metrics.get("active_days") is not None:
                val = float(metrics["active_days"])
                tier_buckets[tier]["active_days"].append(val)
                all_active_days.append(val)
            if metrics.get("mean_score") is not None:
                val = float(metrics["mean_score"])
                tier_buckets[tier]["score"].append(val)
                all_scores.append(val)
            if metrics.get("assessment_completion_rate") is not None:
                val = float(metrics["assessment_completion_rate"])
                tier_buckets[tier]["completion"].append(val)
                all_completions.append(val)

    risk_distribution = [
        RiskCountItem(
            risk_category=tier,
            count=risk_counts[tier],
            percentage=round((risk_counts[tier] / total * 100.0), 2) if total > 0 else 0.0,
        )
        for tier in RISK_ORDER
    ]

    probability_histogram = [
        ProbabilityBinItem(
            bin_label=f"{i * 10}–{(i + 1) * 10}%",
            count=bins[i],
        )
        for i in range(10)
    ]

    course_comparison = [
        CourseRiskComparisonItem(
            course_reference=course,
            total=b["total"],
            low_risk=b["low"],
            medium_risk=b["medium"],
            high_risk=b["high"],
            avg_probability=round(sum(b["probs"]) / len(b["probs"]), 4),
        )
        for course, b in sorted(course_buckets.items())
    ]

    tier_metrics = [
        TierMetricSummary(
            risk_category=tier,
            record_count=risk_counts[tier],
            avg_total_clicks=_safe_mean(tier_buckets[tier]["clicks"]),
            avg_active_days=_safe_mean(tier_buckets[tier]["active_days"]),
            avg_mean_score=_safe_mean(tier_buckets[tier]["score"]),
            avg_completion_rate=_safe_mean(tier_buckets[tier]["completion"]),
        )
        for tier in RISK_ORDER
    ]

    recent_predictions = [
        RecentPredictionItem(
            id=str(doc["_id"]),
            student_reference=str(doc["student_reference"]),
            course_reference=str(doc["course_reference"]),
            model_version=str(doc["model_version"]),
            predicted_probability=float(doc["predicted_probability"]),
            risk_category=doc["risk_category"],
            prediction_timestamp=doc["prediction_timestamp"],
        )
        for doc in docs[:10]
    ]

    return DashboardSummaryResponse(
        total_analyzed=total,
        high_risk_count=risk_counts["High Risk"],
        medium_risk_count=risk_counts["Medium Risk"],
        low_risk_count=risk_counts["Low Risk"],
        avg_withdrawal_probability=_safe_mean(probs),
        risk_distribution=risk_distribution,
        probability_histogram=probability_histogram,
        course_comparison=course_comparison,
        tier_metrics=tier_metrics,
        engagement_summary={
            "records_with_metrics": len(all_clicks),
            "avg_total_clicks": _safe_mean(all_clicks),
            "avg_active_days": _safe_mean(all_active_days),
        },
        assessment_summary={
            "records_with_metrics": len(all_scores),
            "avg_mean_score": _safe_mean(all_scores),
            "avg_completion_rate": _safe_mean(all_completions),
        },
        recent_predictions=recent_predictions,
        available_courses=available_courses,
    )
