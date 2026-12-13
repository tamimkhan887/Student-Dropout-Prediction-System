import json
from collections.abc import Generator
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from app.api.v1.endpoints.models import _get_figures_dir, _get_models_dir
from app.api.v1.endpoints.predictions import _get_service as _get_pred_service
from app.api.v1.endpoints.uploads import _get_service as _get_upload_service
from app.core.config import Settings, get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import token_revocation_store
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.main import create_app
from fastapi import status
from fastapi.testclient import TestClient
from ml.inference.predictor import DropoutInferenceService
from ml.training.trainer import run_training_experiments
from mongomock_motor import AsyncMongoMockClient


@pytest.fixture()
async def e2e_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    auth_rate_limiter.reset()
    token_revocation_store.clear()

    models_dir = tmp_path / "models"
    figures_dir = tmp_path / "figures"
    models_dir.mkdir()
    figures_dir.mkdir()

    rng = np.random.default_rng(7)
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
    run_training_experiments(df=df, models_dir=models_dir, cutoff_day=60, random_state=42)
    (models_dir / "evaluation_report.json").write_text(
        json.dumps(
            {
                "test_set_size": 100,
                "test_withdrawn_count": 30,
                "test_non_withdrawn_count": 70,
                "selected_final_model": "xgboost",
                "selected_operating_threshold": 0.36,
                "models": {
                    "logistic_regression": {"test_metrics_at_tuned_threshold": {"roc_auc": 0.85}},
                    "random_forest": {"test_metrics_at_tuned_threshold": {"roc_auc": 0.86}},
                    "xgboost": {"test_metrics_at_tuned_threshold": {"roc_auc": 0.88}},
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
    # 1. Register & Login as authorized Academic Staff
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

    # 2. Open Dashboard (initially empty)
    dash_empty = e2e_client.get("/api/v1/dashboard/summary")
    assert dash_empty.status_code == status.HTTP_200_OK
    assert dash_empty.json()["total_analyzed"] == 0

    # 3. Upload a valid CSV
    valid_csv = (
        "id_student,code_module,code_presentation,presentation_semester,highest_education,"
        "age_band,num_of_prev_attempts,studied_credits,date_registration,"
        "module_presentation_length,total_clicks,mean_score\n"
        "9001,AAA,2014J,J,A Level or Equivalent,0-35,0,60,-20,268,240,88.0\n"
        "9002,AAA,2014J,J,Lower Than A Level,35-55,1,120,-5,268,15,35.0\n"
    ).encode("utf-8")
    up_valid = e2e_client.post(
        "/api/v1/uploads",
        files={"file": ("valid_batch.csv", valid_csv, "text/csv")},
    )
    assert up_valid.status_code == status.HTTP_201_CREATED
    assert up_valid.json()["processing_summary"]["accepted_rows"] == 2
    assert up_valid.json()["processing_summary"]["rejected_rows"] == 0

    # 4 & 5. Upload an invalid / partially invalid CSV and review validation errors
    invalid_csv = (
        "id_student,code_module,code_presentation,presentation_semester,highest_education,"
        "age_band,num_of_prev_attempts,studied_credits,date_registration,"
        "module_presentation_length,total_clicks,mean_score\n"
        "bad_id,AAA,2014J,J,A Level or Equivalent,0-35,0,60,-20,268,not_a_number,80.0\n"
    ).encode("utf-8")
    up_invalid = e2e_client.post(
        "/api/v1/uploads",
        files={"file": ("invalid_batch.csv", invalid_csv, "text/csv")},
    )
    assert up_invalid.status_code == status.HTTP_201_CREATED
    assert up_invalid.json()["validation_status"] == "invalid"
    assert up_invalid.json()["processing_summary"]["rejected_rows"] == 1
    assert len(up_invalid.json()["processing_summary"]["row_errors"]) == 1

    # 6. Generate individual prediction
    pred_res = e2e_client.post(
        "/api/v1/predictions/predict",
        json={
            "id_student": 9003,
            "code_module": "AAA",
            "code_presentation": "2014J",
            "features": {
                "presentation_semester": "J",
                "highest_education": "A Level or Equivalent",
                "age_band": "0-35",
                "num_of_prev_attempts": 0,
                "studied_credits": 60,
                "date_registration": -12,
                "module_presentation_length": 268,
                "total_clicks": 110,
                "mean_score": 60.0,
            },
        },
    )
    assert pred_res.status_code == status.HTTP_201_CREATED
    pred_id = pred_res.json()["id"]

    # 7. Inspect individual SHAP explanation
    detail = e2e_client.get(f"/api/v1/predictions/{pred_id}")
    assert detail.status_code == status.HTTP_200_OK
    assert len(detail.json()["top_contributing_factors"]) > 0

    # 8. View prediction history & populated dashboard
    hist = e2e_client.get("/api/v1/predictions?page=1&page_size=10")
    assert hist.status_code == status.HTTP_200_OK
    assert hist.json()["total"] == 3

    dash_pop = e2e_client.get("/api/v1/dashboard/summary")
    assert dash_pop.status_code == status.HTTP_200_OK
    assert dash_pop.json()["total_analyzed"] == 3

    # 9. Review model performance
    perf = e2e_client.get("/api/v1/models/evaluation")
    assert perf.status_code == status.HTTP_200_OK
    assert perf.json()["selected_final_model"] == "xgboost"

    # 10. Verify logout revokes session
    logout = e2e_client.post("/api/v1/auth/logout")
    assert logout.status_code == status.HTTP_200_OK
    assert e2e_client.get("/api/v1/dashboard/summary").status_code == status.HTTP_401_UNAUTHORIZED
