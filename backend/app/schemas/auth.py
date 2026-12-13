from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    normalized = value.strip().lower()
    if not EMAIL_REGEX.match(normalized):
        raise ValueError("Invalid email address format.")
    return normalized


class RegisterRequest(BaseModel):
    """Public/controlled staff registration request (always assigns Academic Staff)."""

    name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class AdminCreateUserRequest(BaseModel):
    """Admin-only controlled account creation request."""

    name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["Admin", "Academic Staff"] = "Academic Staff"

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class LoginRequest(BaseModel):
    """Email and password login request."""

    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class UpdateUserStatusRequest(BaseModel):
    """Admin request to update a staff account's status."""

    account_status: Literal["active", "inactive", "suspended"]


class UserResponse(BaseModel):
    """Sanitized user representation (never includes password_hash)."""

    user_id: str
    name: str
    email: str
    role: Literal["Admin", "Academic Staff"]
    account_status: Literal["active", "inactive", "suspended"]
    created_at: datetime


class TokenResponse(BaseModel):
    """Authentication response returning session token and user profile."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserResponse


class MessageResponse(BaseModel):
    """Simple status message response."""

    message: str
