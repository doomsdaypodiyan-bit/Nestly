"""In-app, realtime, email-sink notifications, preferences, and admin audit log routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.platform import (
    AuditLogResponse,
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.services import notification_service

router = APIRouter(prefix="/api", tags=["Notifications & Audit"])


@router.get(
    "/notifications",
    response_model=NotificationListResponse,
    responses={401: {"model": ErrorResponse}},
    summary="List notifications for the signed-in user",
)
def list_notifications(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> NotificationListResponse:
    """Return in-app, realtime, email-sink, and push notifications for the current user."""
    return notification_service.list_my_notifications(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/notifications/read-all",
    responses={401: {"model": ErrorResponse}},
    summary="Mark all unread notifications as read",
)
def mark_all_notifications_read(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> dict[str, int]:
    """Mark every unread notification owned by the current user as read."""
    return notification_service.mark_all_notifications_read(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/notifications/{notification_id}/read",
    response_model=NotificationResponse,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Mark a notification as read",
)
def mark_notification_read(
    notification_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> NotificationResponse:
    """Mark one of the current user's notifications as read."""
    return notification_service.mark_notification_read(
        actor=current_user,
        notification_id=str(notification_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/notifications/preferences",
    response_model=NotificationPreferenceResponse,
    responses={401: {"model": ErrorResponse}},
    summary="Get notification delivery preferences",
)
def get_notification_preferences(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> NotificationPreferenceResponse:
    """Return channel preferences for the signed-in user."""
    return notification_service.get_my_preferences(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )


@router.patch(
    "/notifications/preferences",
    response_model=NotificationPreferenceResponse,
    responses={401: {"model": ErrorResponse}},
    summary="Update notification delivery preferences",
)
def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> NotificationPreferenceResponse:
    """Persist channel preferences (in-app, realtime, email, push)."""
    return notification_service.update_my_preferences(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/audit-logs",
    response_model=list[AuditLogResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List community audit logs (admin only)",
)
def list_audit_logs(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[AuditLogResponse]:
    """Return scrubbed audit trail records for administrators."""
    return notification_service.list_audit_logs(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )
