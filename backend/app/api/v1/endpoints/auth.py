from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.api.v1.dependencies import bearer_scheme, get_current_user, sanitize_user
from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import (
    AuthenticationError,
    AuthorizationError,
    create_access_token,
    decode_access_token,
    hash_password,
    token_revocation_store,
    verify_password,
)
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import AuditLogRepository, UserRepository
from app.models.documents import AuditLogDocument, UserDocument
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register Academic Staff Account",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def register_staff(
    payload: RegisterRequest,
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> UserResponse:
    """Register a new Academic Staff account with securely hashed password."""
    user_repo = UserRepository(db_manager)
    existing = await user_repo.get_by_email(payload.email)
    if existing is not None:
        raise AppException(
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
            error_code="EMAIL_ALREADY_EXISTS",
        )

    user_doc = UserDocument(
        user_id=f"usr-{uuid.uuid4().hex[:12]}",
        name=payload.name.strip(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="Academic Staff",
        account_status="active",
    )
    await user_repo.insert(user_doc)

    audit_repo = AuditLogRepository(db_manager)
    await audit_repo.insert(
        AuditLogDocument(
            user_action="STAFF_REGISTERED",
            relevant_record_reference=user_doc.user_id,
            actor_id=user_doc.user_id,
        )
    )
    logger.info("Registered new staff account", extra={"extra_data": {"user_id": user_doc.user_id}})
    return UserResponse(**sanitize_user(user_doc.model_dump()))


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Staff Login",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def login(
    payload: LoginRequest,
    response: Response,
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Authenticate with email and password, issuing a JWT session token."""
    user_repo = UserRepository(db_manager)
    user_doc = await user_repo.get_by_email(payload.email)

    if user_doc is None or not verify_password(payload.password, user_doc["password_hash"]):
        raise AuthenticationError("Invalid email or password.")

    if user_doc.get("account_status") != "active":
        raise AuthorizationError("Account is inactive or suspended.")

    token, _, expires_in = create_access_token(
        subject=user_doc["user_id"],
        role=user_doc["role"],
        settings=settings,
    )

    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.APP_ENV == "production",
        max_age=expires_in,
    )

    audit_repo = AuditLogRepository(db_manager)
    await audit_repo.insert(
        AuditLogDocument(
            user_action="USER_LOGIN",
            relevant_record_reference=user_doc["user_id"],
            actor_id=user_doc["user_id"],
        )
    )
    logger.info("User authenticated", extra={"extra_data": {"user_id": user_doc["user_id"]}})

    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse(**sanitize_user(user_doc)),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout Current Session",
)
async def logout(
    request: Request,
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: dict[str, Any] = Depends(get_current_user),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    """Revoke current session token and clear authentication cookie."""
    token_payload = current_user.get("_token_payload")
    if token_payload is None:
        raw_token = (
            credentials.credentials
            if credentials
            else request.cookies.get(settings.AUTH_COOKIE_NAME, "")
        )
        token_payload = decode_access_token(raw_token, settings)

    token_revocation_store.revoke(
        jti=str(token_payload["jti"]),
        exp_timestamp=float(token_payload["exp"]),
    )
    response.delete_cookie(key=settings.AUTH_COOKIE_NAME)

    audit_repo = AuditLogRepository(db_manager)
    await audit_repo.insert(
        AuditLogDocument(
            user_action="USER_LOGOUT",
            relevant_record_reference=current_user["user_id"],
            actor_id=current_user["user_id"],
        )
    )
    return MessageResponse(message="Logged out successfully.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get Current Authenticated User",
)
async def get_me(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UserResponse:
    """Return the authenticated user's profile."""
    return UserResponse(**sanitize_user(current_user))


class RiskThresholdPreferences(BaseModel):
    medium_risk_threshold: float = Field(default=0.46, ge=0.05, le=0.90)
    high_risk_threshold: float = Field(default=0.70, ge=0.10, le=0.95)


@router.get(
    "/preferences",
    response_model=RiskThresholdPreferences,
    summary="Get User Risk Threshold Preferences",
)
async def get_user_preferences(
    current_user: dict[str, Any] = Depends(get_current_user),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> RiskThresholdPreferences:
    """Return saved risk threshold cutoffs for the signed-in user."""
    doc = await db_manager.get_collection("user_preferences").find_one(
        {"user_id": current_user["user_id"]}
    )
    if doc is None:
        return RiskThresholdPreferences()
    return RiskThresholdPreferences(
        medium_risk_threshold=float(doc.get("medium_risk_threshold", 0.46)),
        high_risk_threshold=float(doc.get("high_risk_threshold", 0.70)),
    )


@router.put(
    "/preferences",
    response_model=RiskThresholdPreferences,
    summary="Update User Risk Threshold Preferences",
)
async def update_user_preferences(
    payload: RiskThresholdPreferences,
    current_user: dict[str, Any] = Depends(get_current_user),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> RiskThresholdPreferences:
    """Persist custom risk threshold cutoffs for the signed-in user."""
    if payload.medium_risk_threshold >= payload.high_risk_threshold:
        raise AppException(
            message="medium_risk_threshold must be strictly lower than high_risk_threshold.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_code="INVALID_THRESHOLDS",
        )
    await db_manager.get_collection("user_preferences").update_one(
        {"user_id": current_user["user_id"]},
        {
            "$set": {
                "user_id": current_user["user_id"],
                "medium_risk_threshold": payload.medium_risk_threshold,
                "high_risk_threshold": payload.high_risk_threshold,
            }
        },
        upsert=True,
    )
    return payload
