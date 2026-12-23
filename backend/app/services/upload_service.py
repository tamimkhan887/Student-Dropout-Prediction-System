from __future__ import annotations

import csv
import io
import math
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import UploadFile, status

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.connection import COLLECTION_UPLOADS, MongoDatabaseManager
from app.database.repositories import (
    AuditLogRepository,
    ExplanationRepository,
    PredictionRepository,
    UploadRepository,
)
from app.models.documents import (
    AuditLogDocument,
    ExplanationDocument,
    PredictionDocument,
    UploadDocument,
)
from app.schemas.uploads import (
    RowValidationError,
    UploadListResponse,
    UploadPredictionResultItem,
    UploadProcessingSummary,
    UploadResponse,
    UploadResultsResponse,
)
from ml.features.engineering import add_engineered_features
from ml.inference.predictor import DropoutInferenceService

logger = get_logger(__name__)

ALLOWED_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
    "text/plain",
    "application/octet-stream",
}

MAX_UPLOAD_ROWS = 10_000

RAW_NUMERIC_INPUTS = {
    "Age",
    "Mother_Education",
    "Father_Education",
    "Travel_Time",
    "Study_Time",
    "Number_of_Failures",
    "Family_Relationship",
    "Free_Time",
    "Going_Out",
    "Weekend_Alcohol_Consumption",
    "Weekday_Alcohol_Consumption",
    "Health_Status",
    "Number_of_Absences",
    "Grade_1",
    "Grade_2",
}

RAW_CATEGORICAL_INPUTS = {
    "School",
    "Address",
    "Family_Size",
    "Parental_Status",
    "Mother_Job",
    "Father_Job",
    "Reason_for_Choosing_School",
    "Guardian",
    "School_Support",
    "Family_Support",
    "Extra_Paid_Class",
    "Extra_Curricular_Activities",
    "Attended_Nursery",
    "Wants_Higher_Education",
    "Internet_Access",
    "In_Relationship",
}

REQUIRED_CSV_COLUMNS = sorted(RAW_NUMERIC_INPUTS | RAW_CATEGORICAL_INPUTS)


def _sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "uploaded.csv"
    clean = Path(filename).name.strip()
    return clean or "uploaded.csv"


def _parse_row_values(
    raw_row: dict[str, str | None],
    row_number: int,
) -> tuple[dict[str, Any] | None, RowValidationError | None]:
    errors: list[str] = []
    parsed: dict[str, Any] = {}

    raw_sid = (raw_row.get("id_student") or "").strip()
    if raw_sid:
        try:
            sid_int = int(float(raw_sid))
            if sid_int < 1:
                errors.append("'id_student' must be >= 1.")
            else:
                parsed["id_student"] = sid_int
        except ValueError:
            errors.append(f"Invalid integer for 'id_student': '{raw_sid}'.")
    else:
        parsed["id_student"] = row_number

    for col in sorted(RAW_NUMERIC_INPUTS):
        val_str = (raw_row.get(col) or "").strip()
        if val_str == "" or val_str == "?":
            errors.append(f"Missing required numeric feature '{col}'.")
        else:
            try:
                num = float(val_str)
                if math.isnan(num) or math.isinf(num):
                    errors.append(f"Feature '{col}' must be a finite number.")
                else:
                    parsed[col] = num
            except ValueError:
                errors.append(f"Invalid numeric value for '{col}': '{val_str}'.")

    for col in sorted(RAW_CATEGORICAL_INPUTS):
        val_str = (raw_row.get(col) or "").strip()
        if val_str == "" or val_str == "?":
            errors.append(f"Missing required categorical feature '{col}'.")
        else:
            parsed[col] = val_str

    if errors:
        return None, RowValidationError(
            row_number=row_number,
            student_reference=str(parsed.get("id_student") or raw_sid or row_number),
            course_reference=(raw_row.get("School") or "").strip() or None,
            errors=errors,
        )

    return parsed, None


async def process_csv_upload(
    file: UploadFile,
    uploader_id: str,
    db_manager: MongoDatabaseManager,
    inference_service: DropoutInferenceService,
    settings: Settings,
) -> UploadResponse:
    """Validate uploaded CSV, engineer features, run ML + SHAP inference, and persist."""
    safe_name = _sanitize_filename(file.filename)
    if not safe_name.lower().endswith(".csv"):
        raise AppException(
            message="Only .csv files are supported.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_FILE_TYPE",
        )

    if file.content_type and file.content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise AppException(
            message=f"Unsupported content type '{file.content_type}'. Upload a CSV file.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_CONTENT_TYPE",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise AppException(
            message="Uploaded CSV file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_FILE",
        )

    if len(raw_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise AppException(
            message=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB.",
            status_code=status.HTTP_413_CONTENT_ENTITY_TOO_LARGE
            if hasattr(status, "HTTP_413_CONTENT_ENTITY_TOO_LARGE")
            else status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            error_code="FILE_TOO_LARGE",
        )

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppException(
            message="CSV file must be UTF-8 encoded.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_ENCODING",
        ) from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise AppException(
            message="CSV file is missing a header row.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="MISSING_CSV_HEADER",
        )

    present_cols = {c.strip() for c in reader.fieldnames if c}
    missing_cols = sorted(set(REQUIRED_CSV_COLUMNS) - present_cols)

    upload_repo = UploadRepository(db_manager)
    audit_repo = AuditLogRepository(db_manager)

    if missing_cols:
        summary = UploadProcessingSummary(
            total_rows=0,
            accepted_rows=0,
            rejected_rows=0,
            missing_columns=missing_cols,
        )
        upload_doc = UploadDocument(
            uploader=uploader_id,
            original_filename=safe_name,
            validation_status="invalid",
            processing_summary=summary.model_dump(),
        )
        upload_id = await upload_repo.insert(upload_doc)
        await audit_repo.insert(
            AuditLogDocument(
                user_action="CSV_UPLOAD_INVALID_SCHEMA",
                relevant_record_reference=upload_id,
                actor_id=uploader_id,
            )
        )
        stored = await upload_repo.get_by_id(upload_id)
        return UploadResponse(**stored)  # type: ignore[arg-type]

    valid_raw_records: list[dict[str, Any]] = []
    row_errors: list[RowValidationError] = []
    total_rows = 0

    for idx, raw_row in enumerate(reader, start=1):
        total_rows += 1
        if total_rows > MAX_UPLOAD_ROWS:
            raise AppException(
                message=f"CSV exceeds maximum allowed row limit of {MAX_UPLOAD_ROWS:,} rows.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="TOO_MANY_ROWS",
            )
        cleaned_row = {k.strip(): v for k, v in raw_row.items() if k is not None}
        parsed, row_err = _parse_row_values(cleaned_row, idx)
        if row_err is not None:
            row_errors.append(row_err)
        elif parsed is not None:
            valid_raw_records.append(parsed)

    prediction_ids: list[str] = []
    inserted_pred_oids: list[Any] = []
    risk_counts = {"High Risk": 0, "Medium Risk": 0, "Low Risk": 0}

    if valid_raw_records:
        engineered_df = add_engineered_features(
            pd.DataFrame(valid_raw_records), include_sensitive_features=False
        )
        engineered_records = engineered_df.to_dict(orient="records")
        batch_output = inference_service.predict_batch(engineered_records, top_k=8)

        pred_repo = PredictionRepository(db_manager)
        exp_repo = ExplanationRepository(db_manager)

        pref_doc = await db_manager.get_collection("user_preferences").find_one(
            {"user_id": uploader_id}
        )
        med_cutoff = float(pref_doc["medium_risk_threshold"]) if pref_doc else None
        high_cutoff = float(pref_doc["high_risk_threshold"]) if pref_doc else None

        pred_payloads: list[dict[str, Any]] = []
        for rec, pred in zip(engineered_records, batch_output.predictions):
            prob = float(pred.withdrawal_probability)
            if med_cutoff is not None and high_cutoff is not None:
                if prob >= high_cutoff:
                    risk_cat = "High Risk"
                elif prob >= med_cutoff:
                    risk_cat = "Medium Risk"
                else:
                    risk_cat = "Low Risk"
            else:
                risk_cat = pred.risk_category

            risk_counts[risk_cat] += 1
            pred_doc = PredictionDocument(
                student_reference=str(pred.student_course.id_student),
                course_reference=pred.student_course.course_reference,
                owner_id=uploader_id,
                model_version=pred.model_version,
                predicted_probability=prob,
                risk_category=risk_cat,
                summary_metrics={
                    "total_clicks": float(rec["Study_Time"]),
                    "active_days": float(rec["Number_of_Absences"]),
                    "mean_score": float(rec["grade_mean_early"]) * 5.0,
                    "assessment_completion_rate": 1.0
                    if float(rec["Grade_2"]) > 0
                    else 0.5,
                },
            )
            pred_payloads.append(pred_doc.model_dump())

        pred_col = db_manager.get_collection(pred_repo.collection_name)
        pred_insert_res = await pred_col.insert_many(pred_payloads)
        inserted_pred_oids = list(pred_insert_res.inserted_ids)
        prediction_ids = [str(oid) for oid in inserted_pred_oids]

        exp_payloads: list[dict[str, Any]] = []
        for pred_id, pred in zip(prediction_ids, batch_output.predictions):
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
            exp_payloads.append(exp_doc.model_dump())

        exp_col = db_manager.get_collection(exp_repo.collection_name)
        await exp_col.insert_many(exp_payloads)

    validation_status = "valid" if valid_raw_records else "invalid"
    summary = UploadProcessingSummary(
        total_rows=total_rows,
        accepted_rows=len(valid_raw_records),
        rejected_rows=len(row_errors),
        missing_columns=[],
        high_risk_count=risk_counts["High Risk"],
        medium_risk_count=risk_counts["Medium Risk"],
        low_risk_count=risk_counts["Low Risk"],
        row_errors=row_errors[:100],
        prediction_ids=prediction_ids,
    )

    upload_doc = UploadDocument(
        uploader=uploader_id,
        original_filename=safe_name,
        validation_status=validation_status,
        processing_summary=summary.model_dump(),
    )
    upload_id = await upload_repo.insert(upload_doc)
    if inserted_pred_oids:
        await db_manager.get_collection(pred_repo.collection_name).update_many(
            {"_id": {"$in": inserted_pred_oids}},
            {"$set": {"upload_id": upload_id}},
        )

    await audit_repo.insert(
        AuditLogDocument(
            user_action="CSV_UPLOAD_PROCESSED",
            relevant_record_reference=upload_id,
            actor_id=uploader_id,
        )
    )
    logger.info(
        "Processed CSV upload",
        extra={
            "extra_data": {
                "upload_id": upload_id,
                "total_rows": total_rows,
                "accepted_rows": len(valid_raw_records),
                "rejected_rows": len(row_errors),
            }
        },
    )

    stored = await upload_repo.get_by_id(upload_id)
    return UploadResponse(**stored)  # type: ignore[arg-type]


async def get_upload_record(
    upload_id: str,
    db_manager: MongoDatabaseManager,
    owner_id: str | None = None,
) -> UploadResponse:
    """Fetch a single upload metadata record by ID."""
    upload_repo = UploadRepository(db_manager)
    doc = await upload_repo.get_by_id(upload_id)
    if doc is None or (owner_id is not None and doc.get("uploader") != owner_id):
        raise AppException(
            message=f"Upload '{upload_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="UPLOAD_NOT_FOUND",
        )
    return UploadResponse(**doc)


async def get_upload_results(
    upload_id: str,
    page: int,
    page_size: int,
    db_manager: MongoDatabaseManager,
    owner_id: str | None = None,
) -> UploadResultsResponse:
    """Fetch paginated prediction & SHAP results produced by a specific upload."""
    upload = await get_upload_record(upload_id, db_manager, owner_id=owner_id)
    pred_ids: list[str] = upload.processing_summary.get("prediction_ids", [])

    total = len(pred_ids)
    start = (page - 1) * page_size
    page_ids = pred_ids[start : start + page_size]

    pred_repo = PredictionRepository(db_manager)
    exp_repo = ExplanationRepository(db_manager)

    items: list[UploadPredictionResultItem] = []
    for pid in page_ids:
        pred_doc = await pred_repo.get_by_id(pid)
        if pred_doc is None:
            continue
        exp_doc = await exp_repo.get_by_prediction_reference(pid)
        items.append(
            UploadPredictionResultItem(
                id=pred_doc["id"],
                student_reference=pred_doc["student_reference"],
                course_reference=pred_doc["course_reference"],
                model_version=pred_doc["model_version"],
                predicted_probability=pred_doc["predicted_probability"],
                risk_category=pred_doc["risk_category"],
                prediction_timestamp=pred_doc["prediction_timestamp"],
                top_contributing_factors=(
                    exp_doc.get("feature_contributions", []) if exp_doc else []
                ),
            )
        )

    return UploadResultsResponse(
        upload_id=upload_id,
        total=total,
        page=page,
        page_size=page_size,
        items=items,
    )


async def build_upload_filter_clause(
    db_manager: MongoDatabaseManager,
    owner_id: str | None,
    upload_id: str,
) -> dict[str, Any]:
    """Verify upload ownership and build a MongoDB filter for `upload_id`."""
    from bson import ObjectId

    clean_id = upload_id.strip()
    if not ObjectId.is_valid(clean_id):
        raise AppException(
            message=f"Upload '{upload_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="UPLOAD_NOT_FOUND",
        )

    upload_query: dict[str, Any] = {"_id": ObjectId(clean_id)}
    if owner_id is not None:
        upload_query["uploader"] = owner_id
    upload_doc = await db_manager.get_collection(COLLECTION_UPLOADS).find_one(
        upload_query
    )
    if upload_doc is None:
        raise AppException(
            message=f"Upload '{upload_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="UPLOAD_NOT_FOUND",
        )

    raw_ids = upload_doc.get("processing_summary", {}).get("prediction_ids", [])
    oids = [ObjectId(pid) for pid in raw_ids if ObjectId.is_valid(str(pid))]
    if oids:
        return {"$or": [{"upload_id": clean_id}, {"_id": {"$in": oids}}]}
    return {"upload_id": clean_id}


async def list_user_uploads(
    owner_id: str,
    limit: int,
    db_manager: MongoDatabaseManager,
) -> UploadListResponse:
    """List CSV uploads belonging to the authenticated user, newest first."""
    from pymongo import DESCENDING

    collection = db_manager.get_collection(COLLECTION_UPLOADS)
    query = {"uploader": owner_id}
    projection = {
        "processing_summary.prediction_ids": 0,
        "processing_summary.row_errors": 0,
    }
    docs = (
        await collection.find(query, projection)
        .sort("upload_timestamp", DESCENDING)
        .limit(limit)
        .to_list(length=limit)
    )
    total = (
        len(docs)
        if len(docs) < limit
        else await collection.count_documents(query)
    )
    items = [
        UploadResponse(
            id=str(doc["_id"]),
            uploader=str(doc["uploader"]),
            original_filename=str(doc["original_filename"]),
            upload_timestamp=doc["upload_timestamp"],
            validation_status=doc["validation_status"],
            processing_summary=doc.get("processing_summary", {}),
        )
        for doc in docs
    ]
    return UploadListResponse(total=int(total), items=items)
