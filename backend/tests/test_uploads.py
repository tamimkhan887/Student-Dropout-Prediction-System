from collections.abc import Generator
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from app.api.v1.endpoints.uploads import _get_service
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import UserRepository
from app.main import create_app
from app.models.documents import UserDocument
from ml.inference.predictor import DropoutInferenceService
from ml.training.trainer import run_training_experiments


@pytest.fixture()
async def uploads_client(
    tmp_path: Path,
) -> Generator[tuple[TestClient, MongoDatabaseManager], None, None]:
    # Train lightweight model in tmp_path
    rng = np.random.default_rng(42)
    df = pd.DataFrame(
        [
            {
                "code_module": "AAA",
                "code_presentation": "2014J",
                "id_student": sid,
                "presentation_semester": "J",
                "highest_education": "A Level or Equivalent",
                "age_band": "0-35",
                "num_of_prev_attempts": 0,
                "studied_credits": 60,
                "date_registration": -15.0,
                "module_presentation_length": 268,
                "total_clicks": int(rng.integers(0, 300)),
                "mean_score": float(rng.uniform(30, 95)),
                "target": 1 if sid % 3 == 0 else 0,
            }
            for sid in range(1, 51)
        ]
    )
    run_training_experiments(df=df, models_dir=tmp_path, cutoff_day=60, random_state=42)
    inf_service = DropoutInferenceService(
        model_path=tmp_path / "dropout_model.joblib",
        config_path=tmp_path / "model_config.json",
    )

    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_uploads_db"])
    await manager.ensure_indexes()

    user_repo = UserRepository(manager)
    await user_repo.insert(
        UserDocument(
            user_id="usr-staff-up",
            name="Staff Uploader",
            email="uploader@university.edu",
            password_hash=hash_password("UploadPass123!"),
            role="Academic Staff",
            account_status="active",
        )
    )

    test_settings = Settings(
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        JWT_SECRET_KEY="test-uploads-jwt-secret-key-at-least-32-bytes",
    )
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_manager] = lambda: manager
    app.dependency_overrides[_get_service] = lambda: inf_service

    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/login",
            json={"email": "uploader@university.edu", "password": "UploadPass123!"},
        )
        yield client, manager


def test_upload_requires_authentication(
    uploads_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = uploads_client
    client.cookies.clear()
    res = client.post(
        "/api/v1/uploads",
        files={"file": ("test.csv", b"id_student\n1\n", "text/csv")},
    )
    assert res.status_code == status.HTTP_401_UNAUTHORIZED


def test_upload_rejects_non_csv_and_empty_files(
    uploads_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = uploads_client

    bad_ext = client.post(
        "/api/v1/uploads",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == status.HTTP_400_BAD_REQUEST
    assert bad_ext.json()["error_code"] == "INVALID_FILE_TYPE"

    empty_file = client.post(
        "/api/v1/uploads",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_file.status_code == status.HTTP_400_BAD_REQUEST
    assert empty_file.json()["error_code"] == "EMPTY_FILE"


def test_upload_partial_csv_validation_and_results_retrieval(
    uploads_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = uploads_client

    csv_content = (
        "id_student,code_module,code_presentation,presentation_semester,highest_education,"
        "age_band,num_of_prev_attempts,studied_credits,date_registration,"
        "module_presentation_length,total_clicks,mean_score\n"
        "1001,AAA,2014J,J,A Level or Equivalent,0-35,0,60,-20,268,210,82.5\n"
        "bad_id,AAA,2014J,J,A Level or Equivalent,0-35,0,60,-20,268,150,70.0\n"
        "1002,AAA,2014J,J,A Level or Equivalent,0-35,0,60,-10,268,not_num,55.0\n"
        "1003,AAA,2014J,J,HE Qualification,35-55,1,120,-5,268,35,40.0\n"
    ).encode("utf-8")

    upload_res = client.post(
        "/api/v1/uploads",
        files={"file": ("cohort_batch.csv", csv_content, "text/csv")},
    )
    assert upload_res.status_code == status.HTTP_201_CREATED
    body = upload_res.json()
    upload_id = body["id"]
    summary = body["processing_summary"]

    assert body["validation_status"] == "valid"
    assert summary["total_rows"] == 4
    assert summary["accepted_rows"] == 2
    assert summary["rejected_rows"] == 2
    assert len(summary["row_errors"]) == 2
    assert summary["row_errors"][0]["row_number"] == 2
    assert summary["row_errors"][1]["row_number"] == 3

    meta_res = client.get(f"/api/v1/uploads/{upload_id}")
    assert meta_res.status_code == status.HTTP_200_OK
    assert meta_res.json()["original_filename"] == "cohort_batch.csv"

    results_res = client.get(f"/api/v1/uploads/{upload_id}/results?page=1&page_size=10")
    assert results_res.status_code == status.HTTP_200_OK
    results_data = results_res.json()
    assert results_data["total"] == 2
    assert len(results_data["items"]) == 2
    for item in results_data["items"]:
        assert 0.0 <= item["predicted_probability"] <= 1.0
        assert item["risk_category"] in ("Low Risk", "Medium Risk", "High Risk")
        assert len(item["top_contributing_factors"]) > 0
