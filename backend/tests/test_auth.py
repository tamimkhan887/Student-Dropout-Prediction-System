from collections.abc import Generator

import pytest
from app.core.config import Settings, get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import hash_password, token_revocation_store
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import UserRepository
from app.main import create_app
from app.models.documents import UserDocument
from fastapi import status
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient


@pytest.fixture()
async def auth_client() -> Generator[tuple[TestClient, MongoDatabaseManager], None, None]:
    auth_rate_limiter.reset()
    token_revocation_store.clear()

    mock_mongo = AsyncMongoMockClient()
    manager = MongoDatabaseManager()
    manager.set_database(mock_mongo["test_auth_db"])
    await manager.ensure_indexes()

    # Seed one Admin user directly for RBAC testing
    user_repo = UserRepository(manager)
    await user_repo.insert(
        UserDocument(
            user_id="usr-admin-1",
            name="System Admin",
            email="admin@university.edu",
            password_hash=hash_password("AdminPass123!"),
            role="Admin",
            account_status="active",
        )
    )

    test_settings = Settings(
        APP_ENV="testing",
        LOG_LEVEL="WARNING",
        JWT_SECRET_KEY="test-jwt-secret-key-for-pytest-only",
        AUTH_RATE_LIMIT_REQUESTS=5,
        AUTH_RATE_LIMIT_WINDOW_SECONDS=60,
    )
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db_manager] = lambda: manager

    with TestClient(app) as client:
        yield client, manager


def test_staff_registration_login_me_and_logout_flow(
    auth_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = auth_client

    # Register Academic Staff
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Prof. Jane Doe",
            "email": "jane.doe@university.edu",
            "password": "StrongPassword123!",
        },
    )
    assert reg_res.status_code == status.HTTP_201_CREATED
    reg_data = reg_res.json()
    assert reg_data["role"] == "Academic Staff"
    assert "password_hash" not in reg_data

    # Duplicate email rejected
    dup_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Jane Clone",
            "email": "jane.doe@university.edu",
            "password": "StrongPassword123!",
        },
    )
    assert dup_res.status_code == status.HTTP_409_CONFLICT

    # Unauthenticated /me rejected
    assert client.get("/api/v1/auth/me").status_code == status.HTTP_401_UNAUTHORIZED

    # Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "jane.doe@university.edu", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == status.HTTP_200_OK
    token = login_res.json()["access_token"]

    # Authenticated /me succeeds
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == status.HTTP_200_OK
    assert me_res.json()["email"] == "jane.doe@university.edu"

    # Logout revokes token
    logout_res = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_res.status_code == status.HTTP_200_OK
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
        == status.HTTP_401_UNAUTHORIZED
    )


def test_role_based_authorization_admin_vs_academic_staff(
    auth_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = auth_client

    # Register and login as Academic Staff
    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Staff Member",
            "email": "staff@university.edu",
            "password": "StaffPassword123!",
        },
    )
    staff_login = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@university.edu", "password": "StaffPassword123!"},
    )
    staff_token = staff_login.json()["access_token"]

    # Academic Staff forbidden from Admin endpoints
    assert (
        client.get(
            "/api/v1/admin/users", headers={"Authorization": f"Bearer {staff_token}"}
        ).status_code
        == status.HTTP_403_FORBIDDEN
    )
    assert (
        client.get(
            "/api/v1/admin/audit-logs", headers={"Authorization": f"Bearer {staff_token}"}
        ).status_code
        == status.HTTP_403_FORBIDDEN
    )

    # Login as Admin
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@university.edu", "password": "AdminPass123!"},
    )
    admin_token = admin_login.json()["access_token"]

    # Admin can list users, suspend staff, and read audit logs
    users_res = client.get(
        "/api/v1/admin/users", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert users_res.status_code == status.HTTP_200_OK
    assert users_res.json()["total"] == 2
    for u in users_res.json()["items"]:
        assert "password_hash" not in u

    staff_user_id = next(
        u["user_id"] for u in users_res.json()["items"] if u["email"] == "staff@university.edu"
    )
    suspend_res = client.patch(
        f"/api/v1/admin/users/{staff_user_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"account_status": "suspended"},
    )
    assert suspend_res.status_code == status.HTTP_200_OK
    assert suspend_res.json()["account_status"] == "suspended"

    # Suspended user cannot access /me
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {staff_token}"}).status_code
        == status.HTTP_403_FORBIDDEN
    )

    logs_res = client.get(
        "/api/v1/admin/audit-logs", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert logs_res.status_code == status.HTTP_200_OK
    assert logs_res.json()["total"] >= 3


def test_login_rate_limiting(
    auth_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = auth_client

    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@university.edu", "password": "WrongPassword!"},
        )
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    # 6th request within window triggers 429
    rate_limited = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@university.edu", "password": "WrongPassword!"},
    )
    assert rate_limited.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert rate_limited.json()["error_code"] == "RATE_LIMIT_EXCEEDED"


async def test_better_auth_session_cookie_authenticates_user(
    auth_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    from datetime import datetime, timedelta, timezone

    client, db_manager = auth_client
    future = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()

    await db_manager.get_collection("user").insert_one(
        {
            "_id": "ba-user-1",
            "name": "Better Auth Staff",
            "email": "ba-staff@university.edu",
            "role": "Academic Staff",
        }
    )
    await db_manager.get_collection("session").insert_one(
        {
            "_id": "ba-sess-1",
            "token": "raw_ba_token_123",
            "userId": "ba-user-1",
            "expiresAt": future,
        }
    )
    await db_manager.get_collection("session").insert_one(
        {
            "_id": "ba-sess-expired",
            "token": "expired_ba_token",
            "userId": "ba-user-1",
            "expiresAt": past,
        }
    )

    client.cookies.set("better-auth.session_token", "raw_ba_token_123.hmacsig")
    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == status.HTTP_200_OK
    me_data = me_res.json()
    assert me_data["email"] == "ba-staff@university.edu"
    assert me_data["role"] == "Academic Staff"

    client.cookies.set("better-auth.session_token", "expired_ba_token.hmacsig")
    expired_res = client.get("/api/v1/auth/me")
    assert expired_res.status_code == status.HTTP_401_UNAUTHORIZED
    client.cookies.clear()


async def test_user_risk_threshold_preferences_roundtrip(
    auth_client: tuple[TestClient, MongoDatabaseManager],
) -> None:
    client, _ = auth_client
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@university.edu", "password": "AdminPass123!"},
    )
    assert login_res.status_code == status.HTTP_200_OK

    default_res = client.get("/api/v1/auth/preferences")
    assert default_res.status_code == status.HTTP_200_OK
    assert default_res.json() == {
        "medium_risk_threshold": 0.46,
        "high_risk_threshold": 0.70,
    }

    bad_res = client.put(
        "/api/v1/auth/preferences",
        json={"medium_risk_threshold": 0.80, "high_risk_threshold": 0.60},
    )
    assert bad_res.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    update_res = client.put(
        "/api/v1/auth/preferences",
        json={"medium_risk_threshold": 0.35, "high_risk_threshold": 0.65},
    )
    assert update_res.status_code == status.HTTP_200_OK
    assert update_res.json() == {
        "medium_risk_threshold": 0.35,
        "high_risk_threshold": 0.65,
    }

    after_res = client.get("/api/v1/auth/preferences")
    assert after_res.status_code == status.HTTP_200_OK
    assert after_res.json() == {
        "medium_risk_threshold": 0.35,
        "high_risk_threshold": 0.65,
    }
