from fastapi import status
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import AppException
from app.main import create_app


def test_health_check_returns_healthy_status(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == status.HTTP_200_OK
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["service"] == "Student Dropout Risk Prediction API"
    assert payload["version"] == "0.1.0-test"
    assert payload["environment"] == "testing"
    assert "timestamp" in payload


def test_openapi_docs_and_schema_available(client: TestClient) -> None:
    docs_response = client.get("/docs")
    assert docs_response.status_code == status.HTTP_200_OK

    openapi_response = client.get("/api/v1/openapi.json")
    assert openapi_response.status_code == status.HTTP_200_OK
    schema = openapi_response.json()
    assert "/api/v1/health" in schema["paths"]


def test_cors_headers_for_nextjs_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_not_found_returns_structured_error_response(client: TestClient) -> None:
    response = client.get("/api/v1/non-existent-endpoint")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    payload = response.json()
    assert payload["error_code"] == "HTTP_404"
    assert payload["path"] == "/api/v1/non-existent-endpoint"
    assert "message" in payload
    assert "timestamp" in payload


def test_custom_app_exception_handler() -> None:
    app = create_app(Settings(APP_ENV="testing", LOG_LEVEL="WARNING"))

    @app.get("/api/v1/test-error")
    async def trigger_app_error() -> None:
        raise AppException(
            message="Simulated domain error",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DOMAIN_ERROR",
            details={"field": "student_id"},
        )

    with TestClient(app) as local_client:
        response = local_client.get("/api/v1/test-error")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    payload = response.json()
    assert payload["error_code"] == "DOMAIN_ERROR"
    assert payload["message"] == "Simulated domain error"
    assert payload["details"] == {"field": "student_id"}
    assert payload["path"] == "/api/v1/test-error"
