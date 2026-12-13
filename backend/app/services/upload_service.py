from __future__ import annotations

import csv
import io
import math
from pathlib import Path
from typing import Any

from fastapi import UploadFile, status
from ml.inference.predictor import DropoutInferenceService

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.connection import MongoDatabaseManager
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
    UploadPredictionResultItem,
    UploadProcessingSummary,
    UploadResponse,
    UploadResultsResponse,
)

logger = get_logger(__name__)

ALLOWED_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
    "text/plain",
    "application/octet-stream",
}

NULLABLE_NUMERIC_FIELDS = {"date_registration", "days_registered_before_start"}
MAX_UPLOAD_ROWS = 10_000


def _sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "uploaded.csv"
    clean = Path(filename).name.strip()
    return clean or "uploaded.csv"


def _parse_row_values(
    raw_row: dict[str, str | None],
    row_number: int,
    inference_service: DropoutInferenceService,
) -> tuple[dict[str, Any] | None, RowValidationError | None]:
    errors: list[str] = []
    parsed: dict[str, Any] = {}

    raw_sid = (raw_row.get("id_student") or "").strip()
    raw_mod = (raw_row.get("code_module") or "").strip()
    raw_pres = (raw_row.get("code_presentation") or "").strip()

    if not raw_sid:
        errors.append("Missing required field 'id_student'.")
    else:
        try:
            sid_int = int(float(raw_sid))
            if sid_int < 1:
                errors.append("'id_student' must be >= 1.")
            else:
                parsed["id_student"] = sid_int
        except ValueError:
            errors.append(f"Invalid integer for 'id_student': '{raw_sid}'.")

    if not raw_mod:
        errors.append("Missing required field 'code_module'.")
    else:
        parsed["code_module"] = raw_mod

    if not raw_pres:
        errors.append("Missing required field 'code_presentation'.")
    else:
        parsed["code_presentation"] = raw_pres

    numeric_set = set(inference_service.numeric_features)
    for col in inference_service.feature_columns:
        if col in ("code_module", "code_presentation"):
            continue
        raw_val = raw_row.get(col)
        val_str = raw_val.strip() if raw_val is not None else ""

        if col in numeric_set:
            if val_str == "" or val_str == "?":
                if col in NULLABLE_NUMERIC_FIELDS:
                    parsed[col] = None
                else:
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
        else:
            if val_str == "" or val_str == "?":
                errors.append(f"Missing required categorical feature '{col}'.")
            else:
                parsed[col] = val_str

    if errors:
        course_ref = f"{raw_mod}-{raw_pres}" if raw_mod or raw_pres else None
        return None, RowValidationError(
            row_number=row_number,
            student_reference=raw_sid or None,
            course_reference=course_ref,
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
    """Validate uploaded CSV, run batch ML + SHAP inference on valid rows, and persist."""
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

    required_cols = {"id_student", *inference_service.feature_columns}
    present_cols = {c.strip() for c in reader.fieldnames if c}
    missing_cols = sorted(required_cols - present_cols)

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

    valid_records: list[dict[str, Any]] = []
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
        parsed, row_err = _parse_row_values(cleaned_row, idx, inference_service)
        if row_err is not None:
            row_errors.append(row_err)
        elif parsed is not None:
            valid_records.append(parsed)

    prediction_ids: list[str] = []
    risk_counts = {"High Risk": 0, "Medium Risk": 0, "Low Risk": 0}

    if valid_records:
        batch_output = inference_service.predict_batch(valid_records, top_k=8)
        pred_repo = PredictionRepository(db_manager)
        exp_repo = ExplanationRepository(db_manager)

        for rec, pred in zip(valid_records, batch_output.predictions):
            risk_counts[pred.risk_category] += 1
            course_ref = f"{pred.student_course.code_module}-{pred.student_course.code_presentation}"

            summary_metrics: dict[str, float] = {}
            for m_key in (
                "total_clicks",
                "active_days",
                "mean_score",
                "assessment_completion_rate",
            ):
                if m_key in rec and rec[m_key] is not None:
                    summary_metrics[m_key] = float(rec[m_key])

            pred_doc = PredictionDocument(
                student_reference=str(pred.student_course.id_student),
                course_reference=course_ref,
                model_version=pred.model_version,
                predicted_probability=pred.withdrawal_probability,
                risk_category=pred.risk_category,
                summary_metrics=summary_metrics or None,
            )
            pred_id = await pred_repo.insert(pred_doc)
            prediction_ids.append(pred_id)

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

    validation_status = "valid" if valid_records else "invalid"
    summary = UploadProcessingSummary(
        total_rows=total_rows,
        accepted_rows=len(valid_records),
        rejected_rows=len(row_errors),
        missing_columns=[],
        high_risk_count=risk_counts["High Risk"],
        medium_risk_count=risk_counts["Medium Risk"],
        low_risk_count=risk_counts["Low Risk"],
        row_errors=row_errors[:100],  # cap stored row errors to keep document bounded
        prediction_ids=prediction_ids,
    )

    upload_doc = UploadDocument(
        uploader=uploader_id,
        original_filename=safe_name,
        validation_status=validation_status,
        processing_summary=summary.model_dump(),
    )
    upload_id = await upload_repo.insert(upload_doc)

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
                "accepted_rows": len(valid_records),
                "rejected_rows": len(row_errors),
            }
        },
    )

    stored = await upload_repo.get_by_id(upload_id)
    return UploadResponse(**stored)  # type: ignore[arg-type]


async def get_upload_record(
    upload_id: str,
    db_manager: MongoDatabaseManager,
) -> UploadResponse:
    """Fetch a single upload metadata record by ID."""
    upload_repo = UploadRepository(db_manager)
    doc = await upload_repo.get_by_id(upload_id)
    if doc is None:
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
) -> UploadResultsResponse:
    """Fetch paginated prediction & SHAP results produced by a specific upload."""
    upload = await get_upload_record(upload_id, db_manager)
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
