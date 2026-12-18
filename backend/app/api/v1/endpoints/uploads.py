from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from ml.inference.predictor import DropoutInferenceService

from app.api.v1.dependencies import require_roles
from app.core.config import Settings, get_settings
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.schemas.uploads import UploadListResponse, UploadResponse, UploadResultsResponse
from app.services.inference_provider import get_inference_service
from app.services.upload_service import (
    REQUIRED_CSV_COLUMNS,
    get_upload_record,
    get_upload_results,
    list_user_uploads,
    process_csv_upload,
)

router = APIRouter(
    prefix="/uploads",
    tags=["Uploads & Batch Predictions"],
    dependencies=[Depends(require_roles("Admin", "Academic Staff"))],
)


def _get_service(settings: Settings = Depends(get_settings)) -> DropoutInferenceService:
    return get_inference_service(settings)


@router.get(
    "",
    response_model=UploadListResponse,
    summary="List User CSV Uploads",
)
async def list_uploads_for_user(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> UploadListResponse:
    """Return all CSV upload batches belonging to the signed-in user."""
    return await list_user_uploads(
        owner_id=current_user["user_id"],
        limit=limit,
        db_manager=db_manager,
    )


@router.get(
    "/template/columns",
    summary="Get Required CSV Columns",
)
async def get_required_csv_columns() -> dict[str, list[str]]:
    """Return the exact required CSV column names expected for batch upload."""
    return {
        "required_columns": REQUIRED_CSV_COLUMNS,
    }


@router.post(
    "",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload CSV and Run Batch Predictions",
)
async def upload_csv_and_predict(
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
    inference_service: DropoutInferenceService = Depends(_get_service),
    settings: Settings = Depends(get_settings),
) -> UploadResponse:
    """Validate an uploaded CSV, score valid student-course rows, and persist results."""
    return await process_csv_upload(
        file=file,
        uploader_id=current_user["user_id"],
        db_manager=db_manager,
        inference_service=inference_service,
        settings=settings,
    )


@router.get(
    "/{upload_id}",
    response_model=UploadResponse,
    summary="Get Upload Metadata and Summary",
)
async def read_upload_metadata(
    upload_id: str,
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> UploadResponse:
    return await get_upload_record(
        upload_id=upload_id,
        db_manager=db_manager,
        owner_id=current_user["user_id"],
    )


@router.get(
    "/{upload_id}/results",
    response_model=UploadResultsResponse,
    summary="Get Batch Prediction & SHAP Results for Upload",
)
async def read_upload_results(
    upload_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> UploadResultsResponse:
    return await get_upload_results(
        upload_id=upload_id,
        page=page,
        page_size=page_size,
        db_manager=db_manager,
        owner_id=current_user["user_id"],
    )
