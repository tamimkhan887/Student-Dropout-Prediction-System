from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response schema for the service health check endpoint."""

    status: Literal["healthy", "degraded"] = Field(
        ..., description="Current operational status of the API service."
    )
    service: str = Field(..., description="Name of the backend service.")
    version: str = Field(..., description="Current application semantic version.")
    environment: str = Field(..., description="Active runtime environment.")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the health check response.",
    )
