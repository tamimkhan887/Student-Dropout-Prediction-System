from __future__ import annotations

import re
from datetime import datetime, time, timezone
from typing import Any, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, status
from ml.features.engineering import add_engineered_features
from ml.inference.predictor import DropoutInferenceService, InvalidInferenceInputError
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError

from app.api.v1.dependencies import require_roles
from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.database.connection import (
    COLLECTION_PREDICTIONS,
    DatabaseError,
    MongoDatabaseManager,
)
from app.database.dependencies import get_db_manager
from app.database.repositories import (
    AuditLogRepository,
    ExplanationRepository,
    PredictionRepository,
)
from app.models.documents import (
    AuditLogDocument,
    ExplanationDocument,
    PredictionDocument,
)
from app.schemas.predictions import (
    PredictionDetailResponse,
    PredictionHistoryItem,
    PredictionHistoryResponse,
    SinglePredictionRequest,
)
from app.services.inference_provider import get_inference_service
from app.services.upload_service import build_upload_filter_clause

router = APIRouter(
    prefix="/predictions",
    tags=["Predictions & Explanations"],
    dependencies=[Depends(require_roles("Admin", "Academic Staff"))],
)


def _get_service(settings: Settings = Depends(get_settings)) -> DropoutInferenceService:
    return get_inference_service(settings)


@router.post(
    "/predict",
    response_model=PredictionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run Individual Student-Course Prediction with SHAP",
)
async def predict_single_student_course(
    payload: SinglePredictionRequest,
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
    inference_service: DropoutInferenceService = Depends(_get_service),
) -> PredictionDetailResponse:
    """Predict withdrawal risk for one student-course record and persist result + SHAP."""
    record: dict[str, Any] = {
        **payload.features,
        "id_student": payload.id_student,
    }
    if payload.course_reference and "School" not in record:
        record["School"] = payload.course_reference
    if "Grade_1" in record and "Grade_2" in record and "grade_mean_early" not in record:
        import pandas as pd

        record = add_engineered_features(
            pd.DataFrame([record]), include_sensitive_features=False
        ).iloc[0].to_dict()

    try:
        pred = inference_service.predict_one(record, top_k=8)
    except InvalidInferenceInputError as exc:
        raise AppException(
            message=str(exc),
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="INVALID_PREDICTION_INPUT",
        ) from exc

    course_ref = pred.student_course.course_reference
    summary_metrics: dict[str, float] = {}
    if "Study_Time" in record and record["Study_Time"] is not None:
        summary_metrics["total_clicks"] = float(record["Study_Time"])
    if "Number_of_Absences" in record and record["Number_of_Absences"] is not None:
        summary_metrics["active_days"] = float(record["Number_of_Absences"])
    if "grade_mean_early" in record and record["grade_mean_early"] is not None:
        summary_metrics["mean_score"] = float(record["grade_mean_early"]) * 5.0
        summary_metrics["assessment_completion_rate"] = 1.0

    pred_repo = PredictionRepository(db_manager)
    exp_repo = ExplanationRepository(db_manager)
    audit_repo = AuditLogRepository(db_manager)

    pred_doc = PredictionDocument(
        student_reference=str(pred.student_course.id_student),
        course_reference=course_ref,
        owner_id=current_user["user_id"],
        model_version=pred.model_version,
        predicted_probability=pred.withdrawal_probability,
        risk_category=pred.risk_category,
        summary_metrics=summary_metrics or None,
    )
    pred_id = await pred_repo.insert(pred_doc)

    exp_doc = ExplanationDocument(
        prediction_reference=pred_id,
        feature_contributions=[f.model_dump() for f in pred.top_contributing_factors],
        explanation_metadata={
            "algorithm": pred.algorithm,
            "operating_threshold": pred.operating_threshold,
            "positive_risk_factors": [f.model_dump() for f in pred.positive_risk_factors],
            "negative_risk_factors": [f.model_dump() for f in pred.negative_risk_factors],
        },
    )
    await exp_repo.insert(exp_doc)

    await audit_repo.insert(
        AuditLogDocument(
            user_action="SINGLE_PREDICTION_CREATED",
            relevant_record_reference=pred_id,
            actor_id=current_user["user_id"],
        )
    )

    return PredictionDetailResponse(
        id=pred_id,
        student_reference=pred_doc.student_reference,
        course_reference=pred_doc.course_reference,
        model_version=pred_doc.model_version,
        algorithm=pred.algorithm,
        operating_threshold=pred.operating_threshold,
        predicted_probability=pred_doc.predicted_probability,
        risk_category=pred_doc.risk_category,
        prediction_timestamp=pred_doc.prediction_timestamp,
        top_contributing_factors=[f.model_dump() for f in pred.top_contributing_factors],
        positive_risk_factors=[f.model_dump() for f in pred.positive_risk_factors],
        negative_risk_factors=[f.model_dump() for f in pred.negative_risk_factors],
    )


@router.get(
    "",
    response_model=PredictionHistoryResponse,
    summary="List Paginated Prediction History",
)
async def list_prediction_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    student_reference: str | None = Query(default=None),
    risk_category: str | None = Query(default=None),
    course_reference: str | None = Query(default=None),
    upload_id: str | None = Query(default=None),
    sort_by: Literal["timestamp", "probability"] = Query(default="timestamp"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> PredictionHistoryResponse:
    """List historical predictions with search, filters, and pagination."""
    collection = db_manager.get_collection(COLLECTION_PREDICTIONS)
    owner_id = current_user["user_id"]
    query: dict[str, Any] = {"owner_id": owner_id}
    upload_clause: dict[str, Any] = {}
    if upload_id and upload_id.strip():
        upload_clause = await build_upload_filter_clause(db_manager, owner_id, upload_id)
        query.update(upload_clause)

    if student_reference and student_reference.strip():
        escaped = re.escape(student_reference.strip())
        query["student_reference"] = {"$regex": escaped, "$options": "i"}

    if risk_category and risk_category in ("Low Risk", "Medium Risk", "High Risk"):
        query["risk_category"] = risk_category

    if course_reference and course_reference.strip():
        query["course_reference"] = course_reference.strip()

    if start_date is not None or end_date is not None:
        ts_filter: dict[str, Any] = {}
        if start_date is not None:
            ts_filter["$gte"] = datetime.combine(start_date.date(), time.min, tzinfo=timezone.utc)
        if end_date is not None:
            ts_filter["$lte"] = datetime.combine(end_date.date(), time.max, tzinfo=timezone.utc)
        query["prediction_timestamp"] = ts_filter

    skip = (page - 1) * page_size
    try:
        distinct_filter: dict[str, Any] = {"owner_id": owner_id}
        if upload_clause:
            distinct_filter.update(upload_clause)
        available_courses_raw = await collection.distinct(
            "course_reference", distinct_filter
        )
        available_courses = sorted(str(c) for c in available_courses_raw if c)
        total = await collection.count_documents(query)
        sort_field = (
            "predicted_probability"
            if sort_by == "probability"
            else "prediction_timestamp"
        )
        sort_dir = ASCENDING if sort_order == "asc" else DESCENDING
        docs = (
            await collection.find(query)
            .sort(sort_field, sort_dir)
            .skip(skip)
            .limit(page_size)
            .to_list(length=page_size)
        )
    except PyMongoError as exc:
        raise DatabaseError("Failed to query prediction history.") from exc

    items = [
        PredictionHistoryItem(
            id=str(doc["_id"]),
            student_reference=str(doc["student_reference"]),
            course_reference=str(doc["course_reference"]),
            model_version=str(doc["model_version"]),
            predicted_probability=float(doc["predicted_probability"]),
            risk_category=doc["risk_category"],
            prediction_timestamp=doc["prediction_timestamp"],
        )
        for doc in docs
    ]

    return PredictionHistoryResponse(
        total=int(total),
        page=page,
        page_size=page_size,
        available_courses=available_courses,
        items=items,
    )


@router.get(
    "/{prediction_id}",
    response_model=PredictionDetailResponse,
    summary="Get Individual Prediction and SHAP Explanation",
)
async def get_prediction_detail(
    prediction_id: str,
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> PredictionDetailResponse:
    """Return a single prediction record and its persisted SHAP explanation."""
    if not ObjectId.is_valid(prediction_id):
        raise AppException(
            message=f"Prediction '{prediction_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="PREDICTION_NOT_FOUND",
        )

    pred_repo = PredictionRepository(db_manager)
    exp_repo = ExplanationRepository(db_manager)

    pred_doc = await pred_repo.get_by_id(prediction_id)
    if pred_doc is None or pred_doc.get("owner_id") != current_user["user_id"]:
        raise AppException(
            message=f"Prediction '{prediction_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="PREDICTION_NOT_FOUND",
        )

    exp_doc = await exp_repo.get_by_prediction_reference(prediction_id)
    meta = exp_doc.get("explanation_metadata", {}) if exp_doc else {}
    all_factors = exp_doc.get("feature_contributions", []) if exp_doc else []

    pos_factors = meta.get("positive_risk_factors") or [
        f for f in all_factors if float(f.get("shap_value", 0)) > 0
    ]
    neg_factors = meta.get("negative_risk_factors") or [
        f for f in all_factors if float(f.get("shap_value", 0)) < 0
    ]

    return PredictionDetailResponse(
        id=pred_doc["id"],
        student_reference=pred_doc["student_reference"],
        course_reference=pred_doc["course_reference"],
        model_version=pred_doc["model_version"],
        algorithm=str(meta.get("algorithm", "xgboost")),
        operating_threshold=float(meta.get("operating_threshold", 0.36)),
        predicted_probability=float(pred_doc["predicted_probability"]),
        risk_category=pred_doc["risk_category"],
        prediction_timestamp=pred_doc["prediction_timestamp"],
        top_contributing_factors=all_factors,
        positive_risk_factors=pos_factors,
        negative_risk_factors=neg_factors,
    )
