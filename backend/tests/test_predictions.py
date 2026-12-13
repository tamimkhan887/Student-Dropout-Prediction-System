from collections.abc import Generator
from pathlib import Path

import numpy as np
import pandas as pd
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
from ml.inference.predictor import DropoutInferenceService
from ml.training.trainer import run_training_experiments


@pytest.fixture()
async def predictions_client(
    tmp_path: Path,
) -> Generator[TestClient, None, None]:
    rng = np.random.default_rng(99)
    df = pd.DataFrame(
        [
            {
                "code_module": "AAA" if sid % 2 == 0 else "BBB",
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
    manager.set_database(mock_mongo["test_predictions_db"])
    await manager.ensure_indexes()

    user_repo = UserRepository(manager)
    await user_repo.insert(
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
    # Create two predictions
    p1 = predictions_client.post(
        "/api/v1/predictions/predict",
        json={
            "id_student": 5001,
            "code_module": "AAA",
            "code_presentation": "2014J",
            "features": {
                "presentation_semester": "J",
                "highest_education": "A Level or Equivalent",
                "age_band": "0-35",
                "num_of_prev_attempts": 0,
                "studied_credits": 60,
                "date_registration": -20,
                "module_presentation_length": 268,
                "total_clicks": 250,
                "mean_score": 85.0,
            },
        },
    )
    assert p1.status_code == status.HTTP_201_CREATED
    pred_id = p1.json()["id"]
    assert p1.json()["student_reference"] == "5001"
    assert len(p1.json()["top_contributing_factors"]) > 0

    p2 = predictions_client.post(
        "/api/v1/predictions/predict",
        json={
            "id_student": 5002,
            "code_module": "BBB",
            "code_presentation": "2014J",
            "features": {
                "presentation_semester": "J",
                "highest_education": "Lower Than A Level",
                "age_band": "35-55",
                "num_of_prev_attempts": 1,
                "studied_credits": 120,
                "date_registration": -5,
                "module_presentation_length": 268,
                "total_clicks": 15,
                "mean_score": 35.0,
            },
        },
    )
    assert p2.status_code == status.HTTP_201_CREATED

    # History search & filter
    hist = predictions_client.get("/api/v1/predictions?student_reference=5001")
    assert hist.status_code == status.HTTP_200_OK
    assert hist.json()["total"] == 1
    assert hist.json()["items"][0]["id"] == pred_id

    # Detail retrieval
    detail = predictions_client.get(f"/api/v1/predictions/{pred_id}")
    assert detail.status_code == status.HTTP_200_OK
    assert detail.json()["course_reference"] == "AAA-2014J"

    # Unavailable record -> 404
    missing = predictions_client.get("/api/v1/predictions/invalid-id")
    assert missing.status_code == status.HTTP_404_NOT_FOUND
    assert missing.json()["error_code"] == "PREDICTION_NOT_FOUND"
