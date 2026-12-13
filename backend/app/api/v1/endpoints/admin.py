from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.dependencies import require_roles, sanitize_user
from app.core.exceptions import AppException
from app.core.security import hash_password
from app.database.connection import MongoDatabaseManager
from app.database.dependencies import get_db_manager
from app.database.repositories import AuditLogRepository, PaginatedResult, UserRepository
from app.models.documents import AuditLogDocument, UserDocument
from app.schemas.auth import (
    AdminCreateUserRequest,
    UpdateUserStatusRequest,
    UserResponse,
)

router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
    dependencies=[Depends(require_roles("Admin"))],
)


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Staff or Admin Account",
)
async def create_user_account(
    payload: AdminCreateUserRequest,
    admin_user: dict[str, Any] = Depends(require_roles("Admin")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> UserResponse:
    """Controlled account creation by an Admin."""
    user_repo = UserRepository(db_manager)
    if await user_repo.get_by_email(payload.email) is not None:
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
        role=payload.role,
        account_status="active",
    )
    await user_repo.insert(user_doc)

    audit_repo = AuditLogRepository(db_manager)
    await audit_repo.insert(
        AuditLogDocument(
            user_action="ADMIN_CREATED_USER",
            relevant_record_reference=user_doc.user_id,
            actor_id=admin_user["user_id"],
        )
    )
    return UserResponse(**sanitize_user(user_doc.model_dump()))


@router.get(
    "/users",
    response_model=PaginatedResult[UserDocument],
    summary="List Staff Accounts",
)
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> PaginatedResult[UserDocument]:
    """List all staff accounts with pagination (password hashes stripped)."""
    user_repo = UserRepository(db_manager)
    result = await user_repo.list_paginated(page=page, page_size=page_size)
    result.items = [sanitize_user(item) for item in result.items]
    return result


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
    summary="Update Staff Account Status",
)
async def update_user_account_status(
    user_id: str,
    payload: UpdateUserStatusRequest,
    admin_user: dict[str, Any] = Depends(require_roles("Admin")),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> UserResponse:
    """Activate, deactivate, or suspend a staff account."""
    user_repo = UserRepository(db_manager)
    updated = await user_repo.update_status(user_id=user_id, account_status=payload.account_status)
    if updated is None:
        raise AppException(
            message=f"User '{user_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="USER_NOT_FOUND",
        )

    audit_repo = AuditLogRepository(db_manager)
    await audit_repo.insert(
        AuditLogDocument(
            user_action=f"ADMIN_SET_USER_STATUS_{payload.account_status.upper()}",
            relevant_record_reference=user_id,
            actor_id=admin_user["user_id"],
        )
    )
    return UserResponse(**sanitize_user(updated))


@router.get(
    "/audit-logs",
    response_model=PaginatedResult[AuditLogDocument],
    summary="Review System Audit Logs",
)
async def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db_manager: MongoDatabaseManager = Depends(get_db_manager),
) -> PaginatedResult[AuditLogDocument]:
    """Review paginated system activity audit logs (Admin only)."""
    audit_repo = AuditLogRepository(db_manager)
    return await audit_repo.list_paginated(
        page=page, page_size=page_size, sort_field="timestamp"
    )
