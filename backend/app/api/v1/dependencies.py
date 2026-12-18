from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any
from urllib.parse import unquote

from bson import ObjectId
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.security import (
    AuthenticationError,
    AuthorizationError,
    decode_access_token,
)
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def _extract_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
    settings: Settings,
) -> str:
    if credentials is not None and credentials.credentials:
        return credentials.credentials
    cookie_token = request.cookies.get(settings.AUTH_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    raise AuthenticationError("Authentication credentials were not provided.")


def sanitize_user(user_doc: dict[str, Any]) -> dict[str, Any]:
    """Strip sensitive fields such as password_hash from user document."""
    sanitized = dict(user_doc)
    sanitized.pop("password_hash", None)
    return sanitized


def _extract_better_auth_token(request: Request) -> str | None:
    cookie_val = request.cookies.get("better-auth.session_token") or request.cookies.get(
        "__Secure-better-auth.session_token"
    )
    if not cookie_val:
        return None
    decoded = unquote(cookie_val).strip()
    if not decoded:
        return None
    return decoded.split(".", 1)[0]


def _parse_expiry(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


async def _resolve_better_auth_user(
    raw_token: str,
    db_manager: MongoDatabaseManager,
) -> dict[str, Any]:
    session_doc = await db_manager.get_collection("session").find_one(
        {"token": raw_token}
    )
    if session_doc is None:
        raise AuthenticationError("Invalid or expired Better Auth session.")

    expires_at = _parse_expiry(session_doc.get("expiresAt"))
    if expires_at is None or expires_at <= datetime.now(timezone.utc):
        raise AuthenticationError("Better Auth session has expired.")

    user_id = session_doc.get("userId")
    user_col = db_manager.get_collection("user")
    user_doc = await user_col.find_one({"_id": user_id})
    if user_doc is None and isinstance(user_id, str) and ObjectId.is_valid(user_id):
        user_doc = await user_col.find_one({"_id": ObjectId(user_id)})
    if user_doc is None and user_id is not None:
        user_doc = await user_col.find_one({"id": str(user_id)})
    if user_doc is None:
        raise AuthenticationError("User account no longer exists.")

    return {
        "user_id": str(user_doc.get("_id") or user_doc.get("id")),
        "name": str(user_doc.get("name") or ""),
        "email": str(user_doc.get("email") or ""),
        "role": str(user_doc.get("role") or "Academic Staff"),
        "account_status": "active",
        "created_at": user_doc.get("created_at")
        or user_doc.get("createdAt")
        or datetime.now(timezone.utc),
    }


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Resolve and validate the currently authenticated active user."""
    has_jwt = bool(
        (credentials is not None and credentials.credentials)
        or request.cookies.get(settings.AUTH_COOKIE_NAME)
    )
    if not has_jwt:
        ba_token = _extract_better_auth_token(request)
        if ba_token:
            return await _resolve_better_auth_user(ba_token, db_manager)

    token = _extract_token(request, credentials, settings)
    payload = decode_access_token(token, settings)

    user_id = str(payload["sub"])
    user_repo = UserRepository(db_manager)
    user_doc = await user_repo.get_by_user_id(user_id)
    if user_doc is None:
        raise AuthenticationError("User account no longer exists.")

    if user_doc.get("account_status") != "active":
        raise AuthorizationError("User account is not active.")

    sanitized = sanitize_user(user_doc)
    sanitized["_token_payload"] = payload
    return sanitized


def require_roles(*allowed_roles: str) -> Callable[..., Any]:
    """Dependency enforcing that the authenticated user holds one of allowed_roles."""

    async def role_checker(
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if current_user.get("role") not in allowed_roles:
            raise AuthorizationError(
                f"Role '{current_user.get('role')}' does not have permission for this action."
            )
        return current_user

    return role_checker
