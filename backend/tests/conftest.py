from collections.abc import Generator

import pytest
from app.core.config import Settings, get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import token_revocation_store
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _reset_in_memory_auth_state() -> Generator[None, None, None]:
    """Ensure rate limiter and token revocation state do not leak across tests."""
    auth_rate_limiter.reset()
    token_revocation_store.clear()
    yield
    auth_rate_limiter.reset()
    token_revocation_store.clear()


@pytest.fixture()
def test_settings() -> Settings:
    """Provide isolated test settings without relying on local .env files."""
    return Settings(
        APP_NAME="Student Dropout Risk Prediction API",
        APP_VERSION="0.1.0-test",
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        CORS_ORIGINS=["http://localhost:3000"],
    )


@pytest.fixture()
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient configured with test settings."""
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client
