from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppException


class AuthenticationError(AppException):
    """Raised when credentials or session tokens are invalid or expired."""

    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="AUTHENTICATION_ERROR",
        )


class AuthorizationError(AppException):
    """Raised when an authenticated user lacks required permissions."""

    def __init__(self, message: str = "Insufficient permissions.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="AUTHORIZATION_ERROR",
        )


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


class TokenRevocationStore:
    """In-memory store for revoked JWT session IDs (jti) until expiration."""

    def __init__(self) -> None:
        self._revoked: dict[str, float] = {}

    def revoke(self, jti: str, exp_timestamp: float) -> None:
        self._cleanup()
        self._revoked[jti] = exp_timestamp

    def is_revoked(self, jti: str) -> bool:
        self._cleanup()
        return jti in self._revoked

    def clear(self) -> None:
        self._revoked.clear()

    def _cleanup(self) -> None:
        now = datetime.now(timezone.utc).timestamp()
        expired = [k for k, exp in self._revoked.items() if exp <= now]
        for k in expired:
            del self._revoked[k]


token_revocation_store = TokenRevocationStore()


def create_access_token(
    subject: str,
    role: str,
    settings: Settings,
) -> tuple[str, str, int]:
    """Create a signed JWT access token. Returns (token, jti, expires_in_seconds)."""
    if settings.APP_ENV == "production" and "insecure" in settings.JWT_SECRET_KEY.lower():
        raise RuntimeError("JWT_SECRET_KEY must be set to a strong secret in production.")

    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    exp = now + expires_delta
    jti = str(uuid.uuid4())

    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, int(expires_delta.total_seconds())


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate a JWT access token, checking signature, expiry, and revocation."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Session token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc

    jti = payload.get("jti")
    if not jti or token_revocation_store.is_revoked(str(jti)):
        raise AuthenticationError("Session has been logged out or revoked.")

    if not payload.get("sub") or not payload.get("role"):
        raise AuthenticationError("Malformed authentication token.")

    return payload
