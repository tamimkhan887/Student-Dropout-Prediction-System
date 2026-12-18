from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from app.api.v1.endpoints.predictions import _get_service
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import UserRepository
from app.main import create_app
from app.models.documents import UserDocument
from ml.features.engineering import build_feature_dataset
from ml.inference.predictor import DropoutInferenceService
from ml.training.trainer import run_training_experiments
from tests.test_preprocessing import make_synthetic_kaggle_df


@pytest.fixture()
async def predictions_client(
    tmp_path: Path,
) -> Generator[TestClient, None, None]:
    df = build_feature_dataset(make_synthetic_kaggle_df(50))
    run_training_experiments(df=df, models_dir=tmp_path, random_state=42)
    inf_service = DropoutInferenceService(
        model_path=tmp_path / "dropout_model.joblib",
        config_path=tmp_path / "model_config.json",
    )

    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_predictions_db"])
    await manager.ensure_indexes()

    await UserRepository(manager).insert(
        UserDocument(
            user_id="usr-staff-pred",
            name="Staff Predictor",
            email="predictor@university.edu",
            password_hash=hash_password("PredictPass123!"),
            role="Academic Staff",
            account_status="active",
        )
    )

    test_settings = Settings(
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        JWT_SECRET_KEY="test-predictions-jwt-secret-key-at-least-32-bytes",
    )
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_manager] = lambda: manager
    app.dependency_overrides[_get_service] = lambda: inf_service

    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/login",
            json={"email": "predictor@university.edu", "password": "PredictPass123!"},
        )
        yield client


def test_single_prediction_history_filters_and_detail(
    predictions_client: TestClient,
) -> None:
    raw_rows = make_synthetic_kaggle_df(2).drop(columns=["Final_Grade", "Dropped_Out"]).to_dict(
        orient="records"
    )

    p1 = predictions_client.post(
        "/api/v1/predictions/predict",
        json={"id_student": 5001, "course_reference": "GP", "features": raw_rows[0]},
    )
    assert p1.status_code == status.HTTP_201_CREATED
    pred_id = p1.json()["id"]
    assert p1.json()["student_reference"] == "5001"
    assert len(p1.json()["top_contributing_factors"]) > 0

    p2 = predictions_client.post(
        "/api/v1/predictions/predict",
        json={"id_student": 5002, "course_reference": "MS", "features": raw_rows[1]},
    )
    assert p2.status_code == status.HTTP_201_CREATED

    hist = predictions_client.get("/api/v1/predictions?student_reference=5001")
    assert hist.status_code == status.HTTP_200_OK
    assert hist.json()["total"] == 1
    assert hist.json()["items"][0]["id"] == pred_id

    detail = predictions_client.get(f"/api/v1/predictions/{pred_id}")
    assert detail.status_code == status.HTTP_200_OK
    assert detail.json()["course_reference"] == "GP"

    missing = predictions_client.get("/api/v1/predictions/invalid-id")
    assert missing.status_code == status.HTTP_404_NOT_FOUND
