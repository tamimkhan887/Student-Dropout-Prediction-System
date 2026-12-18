from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.database.connection import DatabaseError, db_manager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown lifecycle events."""
    settings = get_settings()
    logger = get_logger(__name__)
    logger.info(
        "Starting FastAPI application",
        extra={
            "extra_data": {
                "service": settings.APP_NAME,
                "version": settings.APP_VERSION,
                "environment": settings.APP_ENV,
            }
        },
    )

    if settings.APP_ENV != "testing":
        db_manager.connect(
            uri=settings.MONGODB_URI,
            db_name=settings.MONGODB_DB_NAME,
            server_selection_timeout_ms=settings.MONGODB_CONNECT_TIMEOUT_MS,
        )
        if await db_manager.ping():
            try:
                await db_manager.ensure_indexes()
            except DatabaseError as exc:
                logger.warning("Index initialization skipped: %s", exc.message)
        else:
            logger.warning("MongoDB is unreachable at startup; running in degraded DB mode.")

    yield

    await db_manager.close()
    logger.info("Shutting down FastAPI application")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app_settings = settings or get_settings()
    setup_logging(app_settings.LOG_LEVEL)

    app = FastAPI(
        title=app_settings.APP_NAME,
        version=app_settings.APP_VERSION,
        description=(
            "REST API for predicting student-course withdrawal risk on OULAD "
            "and explaining predictions with SHAP."
        ),
        openapi_url=f"{app_settings.API_V1_PREFIX}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=app_settings.API_V1_PREFIX)

    return app


app = create_app()
