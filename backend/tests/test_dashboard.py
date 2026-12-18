from collections.abc import Generator
from datetime import datetime, timedelta, timezone

import pytest
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import PredictionRepository, UserRepository
from app.main import create_app
from app.models.documents import PredictionDocument, UserDocument
from fastapi import status
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient


@pytest.fixture()
async def dashboard_client() -> Generator[tuple[TestClient, MongoDatabaseManager, str], None, None]:
    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_dashboard_db"])
    await manager.ensure_indexes()

    user_repo = UserRepository(manager)
    await user_repo.insert(
        UserDocument(
            user_id="usr-staff-dash",
            name="Staff Dash",
            email="dash@university.edu",
            password_hash=hash_password("DashPass123!"),
            role="Academic Staff",
            account_status="active",
        )
    )

    test_settings = Settings(
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        JWT_SECRET_KEY="test-dashboard-jwt-secret-key-at-least-32-bytes",
    )
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_manager] = lambda: manager

    with TestClient(app) as client:
        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": "dash@university.edu", "password": "DashPass123!"},
        )
        token = login_res.json()["access_token"]
        yield client, manager, token


def test_dashboard_requires_authentication(
    dashboard_client: tuple[TestClient, MongoDatabaseManager, str],
) -> None:
    client, _, _ = dashboard_client
    client.cookies.clear()
    res = client.get("/api/v1/dashboard/summary")
    assert res.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_dashboard_summary_empty_and_populated_with_filters(
    dashboard_client: tuple[TestClient, MongoDatabaseManager, str],
) -> None:
    client, manager, token = dashboard_client
    headers = {"Authorization": f"Bearer {token}"}

    # Empty state
    empty_res = client.get("/api/v1/dashboard/summary", headers=headers)
    assert empty_res.status_code == status.HTTP_200_OK
    assert empty_res.json()["total_analyzed"] == 0
    assert empty_res.json()["recent_predictions"] == []

    # Insert real prediction records
    pred_repo = PredictionRepository(manager)
    now = datetime.now(timezone.utc)
    records = [
        PredictionDocument(
            student_reference="stu-101",
            course_reference="AAA-2014J",
            owner_id="usr-staff-dash",
            model_version="1.0.0",
            predicted_probability=0.82,
            risk_category="High Risk",
            prediction_timestamp=now,
            summary_metrics={
                "total_clicks": 40,
                "active_days": 3,
                "mean_score": 45.0,
                "assessment_completion_rate": 0.5,
            },
        ),
        PredictionDocument(
            student_reference="stu-102",
            course_reference="BBB-2014J",
            owner_id="usr-staff-dash",
            model_version="1.0.0",
            predicted_probability=0.45,
            risk_category="Medium Risk",
            prediction_timestamp=now - timedelta(days=2),
            summary_metrics={
                "total_clicks": 150,
                "active_days": 12,
                "mean_score": 65.0,
                "assessment_completion_rate": 0.75,
            },
        ),
        PredictionDocument(
            student_reference="stu-103",
            course_reference="AAA-2014J",
            owner_id="usr-staff-dash",
            model_version="1.0.0",
            predicted_probability=0.12,
            risk_category="Low Risk",
            prediction_timestamp=now,
            summary_metrics={
                "total_clicks": 420,
                "active_days": 28,
                "mean_score": 88.0,
                "assessment_completion_rate": 1.0,
            },
        ),
    ]
    for rec in records:
        await pred_repo.insert(rec)

    full_res = client.get("/api/v1/dashboard/summary", headers=headers)
    assert full_res.status_code == status.HTTP_200_OK
    data = full_res.json()
    assert data["total_analyzed"] == 3
    assert data["high_risk_count"] == 1
    assert data["medium_risk_count"] == 1
    assert data["low_risk_count"] == 1
    assert set(data["available_courses"]) == {"AAA-2014J", "BBB-2014J"}
    assert len(data["recent_predictions"]) == 3
    assert data["engagement_summary"]["records_with_metrics"] == 3

    # Course filter
    filtered_res = client.get(
        "/api/v1/dashboard/summary?course_reference=AAA-2014J", headers=headers
    )
    assert filtered_res.status_code == status.HTTP_200_OK
    assert filtered_res.json()["total_analyzed"] == 2
    assert filtered_res.json()["medium_risk_count"] == 0
