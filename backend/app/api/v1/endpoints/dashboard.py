from __future__ import annotations

from datetime import datetime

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
    start_date: datetime | None = Query(default=None, description="Optional start date (ISO)."),
    end_date: datetime | None = Query(default=None, description="Optional end date (ISO)."),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> DashboardSummaryResponse:
    return await build_dashboard_summary(
        db_manager=db_manager,
        course_reference=course_reference,
        start_date=start_date,
        end_date=end_date,
    )
