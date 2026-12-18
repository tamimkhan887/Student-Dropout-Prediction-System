from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.core.config import Settings, get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import token_revocation_store
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.main import create_app
from fastapi import status
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient


@pytest.fixture()
async def isolation_client() -> tuple[TestClient, MongoDatabaseManager]:
    auth_rate_limiter.reset()
    token_revocation_store.clear()

    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_isolation_db"])
    await manager.ensure_indexes()

    future = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    await manager.get_collection("user").insert_many(
        [
            {
                "_id": "user-a",
                "name": "Staff A",
                "email": "staff_a@university.edu",
                "role": "Academic Staff",
            },
            {
                "_id": "user-b",
                "name": "Staff B",
                "email": "staff_b@university.edu",
                "role": "Academic Staff",
            },
        ]
    )
    await manager.get_collection("session").insert_many(
        [
            {
                "_id": "sess-a",
                "token": "token_user_a",
                "userId": "user-a",
                "expiresAt": future,
            },
            {
                "_id": "sess-b",
                "token": "token_user_b",
                "userId": "user-b",
                "expiresAt": future,
            },
        ]
    )

    test_settings = Settings(
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        JWT_SECRET_KEY="test-jwt-secret-key-for-pytest-only",
    )

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_manager] = lambda: manager

    with TestClient(app) as client:
        yield client, manager

    app.dependency_overrides.clear()


def test_users_cannot_see_each_others_predictions_uploads_or_dashboard(
    isolation_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = isolation_client

    # User A creates a prediction
    client.cookies.set("better-auth.session_token", "token_user_a.sig")
    pred_payload = {
        "id_student": 1001,
        "course_reference": "GP",
        "features": {
            "School": "GP",
            "Gender": "F",
            "Age": 17,
            "Address": "U",
            "Family_Size": "GT3",
            "Parental_Status": "T",
            "Mother_Education": 3,
            "Father_Education": 3,
            "Mother_Job": "teacher",
            "Father_Job": "services",
            "Reason_for_Choosing_School": "course",
            "Guardian": "mother",
            "Travel_Time": 1,
            "Study_Time": 3,
            "Number_of_Failures": 0,
            "School_Support": "no",
            "Family_Support": "yes",
            "Extra_Paid_Class": "no",
            "Extra_Curricular_Activities": "yes",
            "Attended_Nursery": "yes",
            "Wants_Higher_Education": "yes",
            "Internet_Access": "yes",
            "In_Relationship": "no",
            "Family_Relationship": 4,
            "Free_Time": 3,
            "Going_Out": 2,
            "Weekend_Alcohol_Consumption": 1,
            "Weekday_Alcohol_Consumption": 1,
            "Health_Status": 4,
            "Number_of_Absences": 2,
            "Grade_1": 14,
            "Grade_2": 15,
        },
    }
    res_a = client.post("/api/v1/predictions/predict", json=pred_payload)
    assert res_a.status_code == status.HTTP_201_CREATED
    pred_a_id = res_a.json()["id"]

    # User A uploads a CSV
    csv_bytes = (
        "id_student,School,Gender,Age,Address,Family_Size,Parental_Status,"
        "Mother_Education,Father_Education,Mother_Job,Father_Job,"
        "Reason_for_Choosing_School,Guardian,Travel_Time,Study_Time,"
        "Number_of_Failures,School_Support,Family_Support,Extra_Paid_Class,"
        "Extra_Curricular_Activities,Attended_Nursery,Wants_Higher_Education,"
        "Internet_Access,In_Relationship,Family_Relationship,Free_Time,"
        "Going_Out,Weekend_Alcohol_Consumption,Weekday_Alcohol_Consumption,"
        "Health_Status,Number_of_Absences,Grade_1,Grade_2\n"
        "1002,MS,M,18,U,LE3,T,2,2,other,other,home,father,1,2,0,no,yes,"
        "no,no,yes,yes,yes,no,4,3,2,1,1,3,4,12,13\n"
    ).encode("utf-8")
    up_a = client.post(
        "/api/v1/uploads",
        files={"file": ("cohort_a.csv", csv_bytes, "text/csv")},
    )
    assert up_a.status_code == status.HTTP_201_CREATED
    upload_a_id = up_a.json()["id"]

    dash_a = client.get("/api/v1/dashboard/summary")
    assert dash_a.status_code == status.HTTP_200_OK
    assert dash_a.json()["total_analyzed"] == 2

    uploads_a = client.get("/api/v1/uploads")
    assert uploads_a.status_code == status.HTTP_200_OK
    assert uploads_a.json()["total"] == 1
    assert uploads_a.json()["items"][0]["original_filename"] == "cohort_a.csv"

    # Filtering by upload_id shows only that CSV's predictions on dashboard & history
    dash_a_up = client.get(f"/api/v1/dashboard/summary?upload_id={upload_a_id}")
    assert dash_a_up.status_code == status.HTTP_200_OK
    assert dash_a_up.json()["total_analyzed"] == 1

    hist_a_up = client.get(f"/api/v1/predictions?upload_id={upload_a_id}")
    assert hist_a_up.status_code == status.HTTP_200_OK
    assert hist_a_up.json()["total"] == 1
    assert hist_a_up.json()["items"][0]["student_reference"] == "1002"

    # Switch to User B
    client.cookies.set("better-auth.session_token", "token_user_b.sig")

    uploads_b = client.get("/api/v1/uploads")
    assert uploads_b.status_code == status.HTTP_200_OK
    assert uploads_b.json()["total"] == 0
    assert uploads_b.json()["items"] == []

    dash_b = client.get("/api/v1/dashboard/summary")
    assert dash_b.status_code == status.HTTP_200_OK
    assert dash_b.json()["total_analyzed"] == 0
    assert dash_b.json()["available_courses"] == []

    hist_b = client.get("/api/v1/predictions")
    assert hist_b.status_code == status.HTTP_200_OK
    assert hist_b.json()["total"] == 0
    assert hist_b.json()["items"] == []

    # User B cannot read User A's prediction or upload
    assert client.get(f"/api/v1/predictions/{pred_a_id}").status_code == status.HTTP_404_NOT_FOUND
    assert client.get(f"/api/v1/uploads/{upload_a_id}").status_code == status.HTTP_404_NOT_FOUND
    assert client.get(f"/api/v1/uploads/{upload_a_id}/results").status_code == status.HTTP_404_NOT_FOUND
