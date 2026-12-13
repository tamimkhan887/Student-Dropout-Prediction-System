import pytest
from mongomock_motor import AsyncMongoMockClient
from pydantic import ValidationError

from app.database.connection import (
    COLLECTION_AUDIT_LOGS,
    COLLECTION_EXPLANATIONS,
    COLLECTION_PREDICTIONS,
    COLLECTION_UPLOADS,
    COLLECTION_USERS,
    DatabaseError,
    MongoDatabaseManager,
)
from app.database.repositories import (
    AuditLogRepository,
    ExplanationRepository,
    PredictionRepository,
    UploadRepository,
    UserRepository,
)
from app.models.documents import (
    AuditLogDocument,
    ExplanationDocument,
    PredictionDocument,
    UploadDocument,
    UserDocument,
)


@pytest.fixture()
async def db_manager_mock() -> MongoDatabaseManager:
    client = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(client["test_dropout_db"])
    await manager.ensure_indexes()
    return manager


@pytest.mark.asyncio
async def test_ensure_indexes_creates_indexes_on_all_collections(
    db_manager_mock: MongoDatabaseManager,
) -> None:
    for col_name in (
        COLLECTION_USERS,
        COLLECTION_UPLOADS,
        COLLECTION_PREDICTIONS,
        COLLECTION_EXPLANATIONS,
        COLLECTION_AUDIT_LOGS,
    ):
        indexes = await db_manager_mock.get_collection(col_name).index_information()
        assert len(indexes) >= 2


@pytest.mark.asyncio
async def test_user_and_upload_repositories_and_duplicate_handling(
    db_manager_mock: MongoDatabaseManager,
) -> None:
    user_repo = UserRepository(db_manager_mock)
    upload_repo = UploadRepository(db_manager_mock)

    user = UserDocument(
        user_id="usr-001",
        name="Dr. Alice",
        email="alice@university.edu",
        password_hash="hashed-pw",
        role="Academic Staff",
        account_status="active",
    )
    inserted_id = await user_repo.insert(user)
    assert inserted_id

    fetched = await user_repo.get_by_email("alice@university.edu")
    assert fetched is not None
    assert fetched["user_id"] == "usr-001"

    with pytest.raises(DatabaseError, match="Duplicate key"):
        await user_repo.insert(user)

    upload = UploadDocument(
        uploader="usr-001",
        original_filename="cohort_2014j.csv",
        validation_status="valid",
        processing_summary={"rows": 25, "valid": True},
    )
    upload_id = await upload_repo.insert(upload)
    upload_doc = await upload_repo.get_by_id(upload_id)
    assert upload_doc is not None
    assert upload_doc["original_filename"] == "cohort_2014j.csv"


@pytest.mark.asyncio
async def test_prediction_explanation_audit_and_pagination(
    db_manager_mock: MongoDatabaseManager,
) -> None:
    pred_repo = PredictionRepository(db_manager_mock)
    exp_repo = ExplanationRepository(db_manager_mock)
    audit_repo = AuditLogRepository(db_manager_mock)

    for idx in range(1, 6):
        pred = PredictionDocument(
            student_reference=f"stu-{idx}",
            course_reference="BBB-2014J",
            model_version="1.0.0",
            predicted_probability=0.15 * idx,
            risk_category="High Risk" if 0.15 * idx >= 0.65 else "Medium Risk",
        )
        pred_id = await pred_repo.insert(pred)
        if idx == 1:
            await exp_repo.insert(
                ExplanationDocument(
                    prediction_reference=pred_id,
                    feature_contributions=[{"feature": "last_active_day", "shap_value": 0.42}],
                    explanation_metadata={"algorithm": "xgboost", "base_value": -0.1},
                )
            )
            await audit_repo.insert(
                AuditLogDocument(
                    user_action="PREDICTION_CREATED",
                    relevant_record_reference=pred_id,
                    actor_id="usr-001",
                )
            )

    page1 = await pred_repo.list_paginated(page=1, page_size=2)
    page2 = await pred_repo.list_paginated(page=2, page_size=2)
    assert page1.total == 5
    assert len(page1.items) == 2
    assert len(page2.items) == 2

    audit_page = await audit_repo.list_paginated(page=1, page_size=10)
    assert audit_page.total == 1
    assert audit_page.items[0]["user_action"] == "PREDICTION_CREATED"


@pytest.mark.asyncio
async def test_document_validation_and_uninitialized_db_error() -> None:
    with pytest.raises(ValidationError):
        PredictionDocument(
            student_reference="stu-1",
            course_reference="AAA-2014J",
            model_version="1.0.0",
            predicted_probability=1.5,  # invalid > 1.0
            risk_category="High Risk",
        )

    uninitialized_manager = MongoDatabaseManager()
    assert await uninitialized_manager.ping() is False
    pred_repo = PredictionRepository(uninitialized_manager)
    with pytest.raises(DatabaseError, match="not initialized"):
        await pred_repo.list_paginated(page=1, page_size=10)
