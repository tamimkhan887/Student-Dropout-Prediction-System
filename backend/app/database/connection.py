from __future__ import annotations

from typing import Any

from fastapi import status
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError

from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)

COLLECTION_USERS = "users"
COLLECTION_UPLOADS = "uploads"
COLLECTION_PREDICTIONS = "predictions"
COLLECTION_EXPLANATIONS = "explanations"
COLLECTION_AUDIT_LOGS = "audit_logs"


class DatabaseError(AppException):
    """Raised when a MongoDB operation fails or the database is unavailable."""

    def __init__(self, message: str = "Database operation failed.", details: Any = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="DATABASE_ERROR",
            details=details,
        )


class MongoDatabaseManager:
    """Manages the Motor AsyncIO MongoDB client, indexes, and health checks."""

    def __init__(self) -> None:
        self.client: AsyncIOMotorClient | None = None
        self.db: AsyncIOMotorDatabase | None = None

    def connect(
        self,
        uri: str,
        db_name: str,
        server_selection_timeout_ms: int = 3000,
    ) -> None:
        """Initialize the Motor client and database handle."""
        self.client = AsyncIOMotorClient(
            uri,
            serverSelectionTimeoutMS=server_selection_timeout_ms,
        )
        self.db = self.client[db_name]
        logger.info(
            "Initialized MongoDB client",
            extra={"extra_data": {"db_name": db_name}},
        )

    def set_database(self, db: AsyncIOMotorDatabase) -> None:
        """Attach an existing database instance (e.g., for integration testing)."""
        self.db = db

    async def close(self) -> None:
        """Close the MongoDB client connection."""
        if self.client is not None:
            self.client.close()
            self.client = None
        self.db = None
        logger.info("Closed MongoDB connection")

    async def ping(self) -> bool:
        """Return True if MongoDB responds to a ping command."""
        if self.db is None:
            return False
        try:
            await self.db.command("ping")
            return True
        except PyMongoError as exc:
            logger.warning("MongoDB ping failed", extra={"extra_data": {"error": str(exc)}})
            return False

    def get_collection(self, name: str) -> AsyncIOMotorCollection:
        """Return a collection handle or raise DatabaseError if not initialized."""
        if self.db is None:
            raise DatabaseError("MongoDB connection is not initialized.")
        return self.db[name]

    async def ensure_indexes(self) -> None:
        """Create required indexes across all application collections."""
        try:
            users = self.get_collection(COLLECTION_USERS)
            await users.create_index([("user_id", ASCENDING)], unique=True)
            await users.create_index([("email", ASCENDING)], unique=True)

            uploads = self.get_collection(COLLECTION_UPLOADS)
            await uploads.create_index([("uploader", ASCENDING), ("upload_timestamp", DESCENDING)])
            await uploads.create_index([("upload_timestamp", DESCENDING)])

            predictions = self.get_collection(COLLECTION_PREDICTIONS)
            await predictions.create_index([("owner_id", ASCENDING), ("upload_id", ASCENDING)])
            await predictions.create_index([("owner_id", ASCENDING), ("prediction_timestamp", DESCENDING)])
            await predictions.create_index(
                [
                    ("student_reference", ASCENDING),
                    ("course_reference", ASCENDING),
                    ("prediction_timestamp", DESCENDING),
                ]
            )
            await predictions.create_index([("risk_category", ASCENDING)])
            await predictions.create_index([("prediction_timestamp", DESCENDING)])

            user_preferences = self.get_collection("user_preferences")
            await user_preferences.create_index([("user_id", ASCENDING)], unique=True)

            ba_sessions = self.get_collection("session")
            await ba_sessions.create_index([("token", ASCENDING)])

            explanations = self.get_collection(COLLECTION_EXPLANATIONS)
            await explanations.create_index([("prediction_reference", ASCENDING)], unique=True)

            audit_logs = self.get_collection(COLLECTION_AUDIT_LOGS)
            await audit_logs.create_index([("timestamp", DESCENDING)])
            await audit_logs.create_index([("relevant_record_reference", ASCENDING)])

            logger.info("Ensured MongoDB indexes across all 5 collections")
        except PyMongoError as exc:
            logger.error("Failed to create MongoDB indexes", extra={"extra_data": {"error": str(exc)}})
            raise DatabaseError("Failed to initialize database indexes.") from exc


db_manager = MongoDatabaseManager()
