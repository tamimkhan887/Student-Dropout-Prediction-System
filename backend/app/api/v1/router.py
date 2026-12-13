from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, dashboard, health, models, predictions, uploads

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(dashboard.router)
api_v1_router.include_router(uploads.router)
api_v1_router.include_router(predictions.router)
api_v1_router.include_router(models.router)
