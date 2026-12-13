from collections.abc import Generator
import json
from pathlib import Path

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from app.api.v1.endpoints.models import _get_figures_dir, _get_models_dir
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import UserRepository
from app.main import create_app
from app.models.documents import UserDocument


@pytest.fixture()
async def eval_api_client(
    tmp_path: Path,
) -> Generator[tuple[TestClient, Path], None, None]:
    models_dir = tmp_path / "models"
    figures_dir = tmp_path / "figures"
    models_dir.mkdir()
    figures_dir.mkdir()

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
    (models_dir / "model_config.json").write_text(
        json.dumps({"cutoff_day": 60, "model_version": "1.0.0"}),
        encoding="utf-8",
    )
    (figures_dir / "roc_curves_comparison.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_eval_api_db"])
    await manager.ensure_indexes()

    await UserRepository(manager).insert(
        UserDocument(
            user_id="usr-eval-1",
            name="Staff Evaluator",
            email="eval@university.edu",
            password_hash=hash_password("EvalPass123!"),
            role="Academic Staff",
            account_status="active",
        )
    )

    test_settings = Settings(
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        JWT_SECRET_KEY="test-eval-api-jwt-secret-key-at-least-32-bytes",
    )
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_manager] = lambda: manager
    app.dependency_overrides[_get_models_dir] = lambda: models_dir
    app.dependency_overrides[_get_figures_dir] = lambda: figures_dir

    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/login",
            json={"email": "eval@university.edu", "password": "EvalPass123!"},
        )
        yield client, models_dir


def test_get_model_evaluation_and_whitelisted_figures(
    eval_api_client: tuple[TestClient, Path],
) -> None:
    client, _ = eval_api_client

    res = client.get("/api/v1/models/evaluation")
    assert res.status_code == status.HTTP_200_OK
    body = res.json()
    assert body["selected_final_model"] == "xgboost"
    assert body["selected_operating_threshold"] == 0.36
    assert body["dataset_info"]["test_set_size"] == 100
    assert set(body["models"].keys()) == {
        "logistic_regression",
        "random_forest",
        "xgboost",
    }

    fig_res = client.get("/api/v1/models/figures/roc_curves_comparison.png")
    assert fig_res.status_code == status.HTTP_200_OK
    assert fig_res.headers["content-type"] == "image/png"

    bad_fig = client.get("/api/v1/models/figures/secret.env")
    assert bad_fig.status_code == status.HTTP_404_NOT_FOUND
