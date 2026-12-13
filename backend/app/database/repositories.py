from __future__ import annotations

from typing import Any, Generic, TypeVar

from bson import ObjectId
from pydantic import BaseModel, Field
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.logging import get_logger
from app.database.connection import (
    COLLECTION_AUDIT_LOGS,
    COLLECTION_EXPLANATIONS,
    COLLECTION_PREDICTIONS,
    COLLECTION_UPLOADS,
    COLLECTION_USERS,
    DatabaseError,
    MongoDatabaseManager,
)
from app.models.documents import (
    AuditLogDocument,
    ExplanationDocument,
    PredictionDocument,
    UploadDocument,
    UserDocument,
)

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class PaginatedResult(BaseModel, Generic[T]):
    """Generic paginated response container for historical records."""

    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    items: list[dict[str, Any]]


def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert MongoDB ObjectId `_id` to string `id` for JSON serialization."""
    serialized = dict(doc)
    if "_id" in serialized:
        serialized["id"] = str(serialized.pop("_id"))
    return serialized


class BaseRepository(Generic[T]):
    """Base async MongoDB repository with Pydantic validation and pagination."""

    collection_name: str
    model_cls: type[T]

    def __init__(self, manager: MongoDatabaseManager) -> None:
        self.manager = manager

    async def insert(self, document: T) -> str:
        """Validate and insert a Pydantic document, returning its string ID."""
        validated = self.model_cls.model_validate(document)
        collection = self.manager.get_collection(self.collection_name)
        try:
            result = await collection.insert_one(validated.model_dump())
            return str(result.inserted_id)
        except DuplicateKeyError as exc:
            raise DatabaseError(
                f"Duplicate key in collection '{self.collection_name}'.",
                details={"collection": self.collection_name},
            ) from exc
        except PyMongoError as exc:
            logger.error(
                "MongoDB insert failed",
                extra={"extra_data": {"collection": self.collection_name, "error": str(exc)}},
            )
            raise DatabaseError(f"Failed to insert into '{self.collection_name}'.") from exc

    async def get_by_id(self, record_id: str) -> dict[str, Any] | None:
        """Fetch a single document by string ObjectId."""
        collection = self.manager.get_collection(self.collection_name)
        try:
            obj_id = ObjectId(record_id)
        except Exception:
            return None
        try:
            doc = await collection.find_one({"_id": obj_id})
            return _serialize_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            logger.error(
                "MongoDB find_one failed",
                extra={"extra_data": {"collection": self.collection_name, "error": str(exc)}},
            )
            raise DatabaseError(f"Failed to query '{self.collection_name}'.") from exc

    async def list_paginated(
        self,
        page: int = 1,
        page_size: int = 20,
        filters: dict[str, Any] | None = None,
        sort_field: str = "_id",
        sort_direction: int = DESCENDING,
    ) -> PaginatedResult[T]:
        """Return paginated documents matching optional filters."""
        if page < 1 or page_size < 1:
            raise ValueError("page and page_size must be >= 1.")

        collection = self.manager.get_collection(self.collection_name)
        query = filters or {}
        skip = (page - 1) * page_size

        try:
            total = await collection.count_documents(query)
            cursor = (
                collection.find(query)
                .sort(sort_field, sort_direction)
                .skip(skip)
                .limit(page_size)
            )
            docs = await cursor.to_list(length=page_size)
            return PaginatedResult[T](
                total=int(total),
                page=page,
                page_size=page_size,
                items=[_serialize_doc(d) for d in docs],
            )
        except PyMongoError as exc:
            logger.error(
                "MongoDB paginated query failed",
                extra={"extra_data": {"collection": self.collection_name, "error": str(exc)}},
            )
            raise DatabaseError(f"Failed to list records from '{self.collection_name}'.") from exc


class UserRepository(BaseRepository[UserDocument]):
    collection_name = COLLECTION_USERS
    model_cls = UserDocument

    async def get_by_email(self, email: str) -> dict[str, Any] | None:
        collection = self.manager.get_collection(self.collection_name)
        try:
            doc = await collection.find_one({"email": email})
            return _serialize_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise DatabaseError("Failed to query user by email.") from exc

    async def get_by_user_id(self, user_id: str) -> dict[str, Any] | None:
        collection = self.manager.get_collection(self.collection_name)
        try:
            doc = await collection.find_one({"user_id": user_id})
            return _serialize_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise DatabaseError("Failed to query user by user_id.") from exc

    async def update_status(self, user_id: str, account_status: str) -> dict[str, Any] | None:
        collection = self.manager.get_collection(self.collection_name)
        try:
            result = await collection.find_one_and_update(
                {"user_id": user_id},
                {"$set": {"account_status": account_status}},
                return_document=True,
            )
            return _serialize_doc(result) if result is not None else None
        except PyMongoError as exc:
            raise DatabaseError("Failed to update user status.") from exc


class UploadRepository(BaseRepository[UploadDocument]):
    collection_name = COLLECTION_UPLOADS
    model_cls = UploadDocument


class PredictionRepository(BaseRepository[PredictionDocument]):
    collection_name = COLLECTION_PREDICTIONS
    model_cls = PredictionDocument


class ExplanationRepository(BaseRepository[ExplanationDocument]):
    collection_name = COLLECTION_EXPLANATIONS
    model_cls = ExplanationDocument

    async def get_by_prediction_reference(
        self, prediction_reference: str
    ) -> dict[str, Any] | None:
        collection = self.manager.get_collection(self.collection_name)
        try:
            doc = await collection.find_one({"prediction_reference": prediction_reference})
            return _serialize_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise DatabaseError("Failed to query explanation.") from exc


class AuditLogRepository(BaseRepository[AuditLogDocument]):
    collection_name = COLLECTION_AUDIT_LOGS
    model_cls = AuditLogDocument
