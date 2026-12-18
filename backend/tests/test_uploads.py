from collections.abc import Generator
from pathlib import Path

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
from ml.features.engineering import build_feature_dataset
from ml.inference.predictor import DropoutInferenceService
from ml.training.trainer import run_training_experiments
from tests.test_preprocessing import make_synthetic_kaggle_df


@pytest.fixture()
async def uploads_client(
    tmp_path: Path,
) -> Generator[tuple[TestClient, MongoDatabaseManager], None, None]:
    df = build_feature_dataset(make_synthetic_kaggle_df(50))
    run_training_experiments(df=df, models_dir=tmp_path, random_state=42)
    inf_service = DropoutInferenceService(
        model_path=tmp_path / "dropout_model.joblib",
        config_path=tmp_path / "model_config.json",
    )

    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_uploads_db"])
    await manager.ensure_indexes()

    await UserRepository(manager).insert(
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
        files={"file": ("test.csv", b"School\nGP\n", "text/csv")},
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

    empty_file = client.post(
        "/api/v1/uploads",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_file.status_code == status.HTTP_400_BAD_REQUEST


def test_upload_partial_csv_validation_and_results_retrieval(
    uploads_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = uploads_client

    raw_df = make_synthetic_kaggle_df(3)
    raw_df["Grade_1"] = raw_df["Grade_1"].astype(object)
    raw_df.loc[1, "Grade_1"] = "not_a_number"  # inject invalid cell in row 2
    csv_bytes = raw_df.to_csv(index=False).encode("utf-8")

    upload_res = client.post(
        "/api/v1/uploads",
        files={"file": ("student_dropout_batch.csv", csv_bytes, "text/csv")},
    )
    assert upload_res.status_code == status.HTTP_201_CREATED
    body = upload_res.json()
    upload_id = body["id"]
    summary = body["processing_summary"]

    assert body["validation_status"] == "valid"
    assert summary["total_rows"] == 3
    assert summary["accepted_rows"] == 2
    assert summary["rejected_rows"] == 1
    assert summary["row_errors"][0]["row_number"] == 2

    results_res = client.get(f"/api/v1/uploads/{upload_id}/results?page=1&page_size=10")
    assert results_res.status_code == status.HTTP_200_OK
    assert results_res.json()["total"] == 2
    assert len(results_res.json()["items"][0]["top_contributing_factors"]) > 0
