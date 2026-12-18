from collections.abc import Generator
import json
from pathlib import Path

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from app.api.v1.endpoints.models import _get_figures_dir, _get_models_dir
from app.api.v1.endpoints.predictions import _get_service as _get_pred_service
from app.api.v1.endpoints.uploads import _get_service as _get_upload_service
from app.core.config import Settings, get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import token_revocation_store
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.main import create_app
from ml.features.engineering import build_feature_dataset
from ml.inference.predictor import DropoutInferenceService
from ml.training.trainer import run_training_experiments
from tests.test_preprocessing import make_synthetic_kaggle_df


@pytest.fixture()
async def e2e_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    auth_rate_limiter.reset()
    token_revocation_store.clear()

    models_dir = tmp_path / "models"
    figures_dir = tmp_path / "figures"
    models_dir.mkdir()
    figures_dir.mkdir()

    df = build_feature_dataset(make_synthetic_kaggle_df(50))
    run_training_experiments(df=df, models_dir=models_dir, random_state=42)
    (models_dir / "evaluation_report.json").write_text(
        json.dumps(
            {
                "test_set_size": 100,
                "test_withdrawn_count": 15,
                "test_non_withdrawn_count": 85,
                "selected_final_model": "random_forest",
                "selected_operating_threshold": 0.46,
                "models": {
                    "logistic_regression": {"test_metrics_at_tuned_threshold": {"roc_auc": 0.92}},
                    "random_forest": {"test_metrics_at_tuned_threshold": {"roc_auc": 0.94}},
                    "xgboost": {"test_metrics_at_tuned_threshold": {"roc_auc": 0.94}},
                },
            }
        ),
        encoding="utf-8",
    )
    inf_service = DropoutInferenceService(
        model_path=models_dir / "dropout_model.joblib",
        config_path=models_dir / "model_config.json",
    )

    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_e2e_db"])
    await manager.ensure_indexes()

    test_settings = Settings(
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        JWT_SECRET_KEY="test-e2e-jwt-secret-key-at-least-32-bytes",
    )
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_manager] = lambda: manager
    app.dependency_overrides[_get_upload_service] = lambda: inf_service
    app.dependency_overrides[_get_pred_service] = lambda: inf_service
    app.dependency_overrides[_get_models_dir] = lambda: models_dir
    app.dependency_overrides[_get_figures_dir] = lambda: figures_dir

    with TestClient(app) as client:
        yield client


def test_complete_end_to_end_staff_workflow(e2e_client: TestClient) -> None:
    reg = e2e_client.post(
        "/api/v1/auth/register",
        json={
            "name": "Dr. E2E Advisor",
            "email": "e2e@university.edu",
            "password": "E2ePassword123!",
        },
    )
    assert reg.status_code == status.HTTP_201_CREATED

    login = e2e_client.post(
        "/api/v1/auth/login",
        json={"email": "e2e@university.edu", "password": "E2ePassword123!"},
    )
    assert login.status_code == status.HTTP_200_OK

    dash_empty = e2e_client.get("/api/v1/dashboard/summary")
    assert dash_empty.status_code == status.HTTP_200_OK
    assert dash_empty.json()["total_analyzed"] == 0

    valid_csv = make_synthetic_kaggle_df(2).to_csv(index=False).encode("utf-8")
    up_valid = e2e_client.post(
        "/api/v1/uploads",
        files={"file": ("valid_batch.csv", valid_csv, "text/csv")},
    )
    assert up_valid.status_code == status.HTTP_201_CREATED
    assert up_valid.json()["processing_summary"]["accepted_rows"] == 2

    invalid_df = make_synthetic_kaggle_df(1)
    invalid_df["Grade_1"] = invalid_df["Grade_1"].astype(object)
    invalid_df.loc[0, "Grade_1"] = "bad_grade"
    up_invalid = e2e_client.post(
        "/api/v1/uploads",
        files={"file": ("invalid_batch.csv", invalid_df.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert up_invalid.status_code == status.HTTP_201_CREATED
    assert up_invalid.json()["validation_status"] == "invalid"
    assert up_invalid.json()["processing_summary"]["rejected_rows"] == 1

    raw_row = make_synthetic_kaggle_df(1).drop(columns=["Final_Grade", "Dropped_Out"]).iloc[0].to_dict()
    pred_res = e2e_client.post(
        "/api/v1/predictions/predict",
        json={"id_student": 9003, "course_reference": "GP", "features": raw_row},
    )
    assert pred_res.status_code == status.HTTP_201_CREATED
    pred_id = pred_res.json()["id"]

    detail = e2e_client.get(f"/api/v1/predictions/{pred_id}")
    assert detail.status_code == status.HTTP_200_OK
    assert len(detail.json()["top_contributing_factors"]) > 0

    hist = e2e_client.get("/api/v1/predictions?page=1&page_size=10")
    assert hist.status_code == status.HTTP_200_OK
    assert hist.json()["total"] == 3

    perf = e2e_client.get("/api/v1/models/evaluation")
    assert perf.status_code == status.HTTP_200_OK
    assert perf.json()["selected_final_model"] == "random_forest"

    logout = e2e_client.post("/api/v1/auth/logout")
    assert logout.status_code == status.HTTP_200_OK
    assert e2e_client.get("/api/v1/dashboard/summary").status_code == status.HTTP_401_UNAUTHORIZED
