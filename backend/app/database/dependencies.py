from app.database.connection import MongoDatabaseManager, db_manager


def get_db_manager() -> MongoDatabaseManager:
    """FastAPI dependency returning the shared MongoDatabaseManager."""
    return db_manager
