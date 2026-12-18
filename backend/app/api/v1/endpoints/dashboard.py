from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.v1.dependencies import require_roles
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.schemas.dashboard import DashboardSummaryResponse
from app.services.dashboard_service import build_dashboard_summary

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
    dependencies=[Depends(require_roles("Admin", "Academic Staff"))],
)


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Get Dashboard Analytics Summary",
    description="Aggregates risk counts, distributions, engagement/assessment summaries, and recent predictions from MongoDB.",
)
async def get_dashboard_summary(
    course_reference: str | None = Query(default=None, description="Optional course filter."),
    upload_id: str | None = Query(default=None, description="Optional uploaded CSV batch ID filter."),
    start_date: datetime | None = Query(default=None, description="Optional start date (ISO)."),
    end_date: datetime | None = Query(default=None, description="Optional end date (ISO)."),
    current_user: dict[str, Any] = Depends(require_roles("Admin", "Academic Staff")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> DashboardSummaryResponse:
    return await build_dashboard_summary(
        db_manager=db_manager,
        owner_id=current_user["user_id"],
        course_reference=course_reference,
        upload_id=upload_id,
        start_date=start_date,
        end_date=end_date,
    )
