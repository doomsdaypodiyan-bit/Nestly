"""In-app and simulated development email-sink notification service."""

from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.platform import AuditLogResponse, NotificationListResponse, NotificationResponse
from app.services.common import require_roles


def send_safe_notification(
    repo: DataRepository,
    recipient_id: str,
    event_type: str,
    title: str,
    body: str,
    channel: str = "in_app",
    access_token: str | None = None,
) -> NotificationResponse | None:
    """Persist a notification without crashing the primary workflow on delivery error."""
    delivery_status = "simulated_sink" if channel == "email_sink" else "sent"
    try:
        return repo.create_notification(
            recipient_id=recipient_id,
            channel=channel,
            event_type=event_type,
            title=title,
            body=body,
            delivery_status=delivery_status,
            access_token=access_token,
        )
    except Exception:
        return None


def list_my_notifications(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> NotificationListResponse:
    """List notifications for the signed-in user."""
    items = repo.list_notifications(actor.id, limit=30, access_token=access_token)
    unread = sum(1 for n in items if n.read_at is None)
    return NotificationListResponse(items=items, unread_count=unread)


def mark_notification_read(
    actor: CurrentUserResponse,
    notification_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> NotificationResponse:
    """Mark one notification as read for its owner."""
    updated = repo.mark_notification_read(notification_id, actor.id, access_token)
    if updated is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
            error_code="NOTIFICATION_NOT_FOUND",
        )
    return updated


def list_audit_logs(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[AuditLogResponse]:
    """Return audit logs (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can view audit logs.")
    return repo.list_audit_logs(limit=50, access_token=access_token)
