from __future__ import annotations

from collections.abc import Callable
from typing import Any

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


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Resolve and validate the currently authenticated active user."""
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
