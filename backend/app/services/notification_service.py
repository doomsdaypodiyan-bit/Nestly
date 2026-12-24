"""Centralized multi-channel Notification Agent service (in-app, realtime, email, push)."""

import os
import smtplib
from email.message import EmailMessage
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.platform import (
    AuditLogResponse,
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.services.common import require_roles


def _infer_category_and_link(event_type: str) -> tuple[str, str]:
    evt = event_type.lower()
    if any(k in evt for k in ("complaint", "work_order", "ticket", "maintenance")):
        return "maintenance", "complaints"
    if any(k in evt for k in ("visitor", "security", "alert", "delivery_arrived")):
        return "security", "visitors" if "visitor" in evt else ("deliveries" if "delivery" in evt else "security_alerts")
    if "booking" in evt:
        return "bookings", "facilities"
    if any(k in evt for k in ("grocery", "order_", "group_purchase", "delivery_notification")):
        return "grocery", "grocery"
    if any(k in evt for k in ("workflow", "approval")):
        return "workflow", "ai_control"
    return "general", "notifications"


def _try_send_smtp_email(recipient_email: str | None, title: str, body: str) -> bool:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    if not smtp_host or not recipient_email:
        return False
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user or "noreply@nestly.local")
    msg = EmailMessage()
    msg["Subject"] = f"[Nestly] {title}"
    msg["From"] = smtp_from
    msg["To"] = recipient_email
    msg.set_content(body)
    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=5) as server:
            if smtp_user and smtp_pass:
                server.starttls()
                server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True
    except Exception:
        return False


def send_safe_notification(
    repo: DataRepository,
    recipient_id: str,
    event_type: str,
    title: str,
    body: str,
    channel: str = "in_app",
    category: str | None = None,
    priority: str = "normal",
    deep_link: str | None = None,
    dedupe_key: str | None = None,
    recipient_email: str | None = None,
    access_token: str | None = None,
) -> NotificationResponse | None:
    """Persist a deduplicated notification without crashing the primary workflow."""
    try:
        if dedupe_key and repo.notification_exists_by_dedupe_key(
            recipient_id, dedupe_key, access_token
        ):
            return None

        inferred_cat, inferred_link = _infer_category_and_link(event_type)
        resolved_category = category or inferred_cat
        resolved_link = deep_link or inferred_link

        prefs = repo.get_notification_preferences(recipient_id, access_token)
        if channel == "in_app" and not prefs.in_app_enabled:
            return None

        delivery_status = "simulated_sink" if channel == "email_sink" else "sent"
        created = repo.create_notification(
            recipient_id=recipient_id,
            channel=channel,
            event_type=event_type,
            title=title,
            body=body,
            delivery_status=delivery_status,
            category=resolved_category,
            priority=priority,
            deep_link=resolved_link,
            dedupe_key=dedupe_key,
            access_token=access_token,
        )

        # Optional secondary email dispatch when enabled by user preferences
        if channel == "in_app" and prefs.email_enabled:
            sent_real = _try_send_smtp_email(recipient_email, title, body)
            if not sent_real:
                repo.create_notification(
                    recipient_id=recipient_id,
                    channel="email_sink",
                    event_type=event_type,
                    title=title,
                    body=body,
                    delivery_status="simulated_sink",
                    category=resolved_category,
                    priority=priority,
                    deep_link=resolved_link,
                    dedupe_key=f"{dedupe_key}:email" if dedupe_key else None,
                    access_token=access_token,
                )
        return created
    except Exception:
        return None


def list_my_notifications(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> NotificationListResponse:
    """List notifications for the signed-in user."""
    items = repo.list_notifications(actor.id, limit=50, access_token=access_token)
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


def mark_all_notifications_read(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> dict[str, int]:
    """Mark all unread notifications for the signed-in user as read."""
    count = repo.mark_all_notifications_read(actor.id, access_token)
    return {"marked_read": count}


def get_my_preferences(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> NotificationPreferenceResponse:
    """Return notification channel preferences for the signed-in user."""
    return repo.get_notification_preferences(actor.id, access_token)


def update_my_preferences(
    actor: CurrentUserResponse,
    payload: NotificationPreferenceUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> NotificationPreferenceResponse:
    """Update notification channel preferences for the signed-in user."""
    return repo.upsert_notification_preferences(actor.id, payload, access_token)


def list_audit_logs(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[AuditLogResponse]:
    """Return audit logs (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can view audit logs.")
    return repo.list_audit_logs(limit=50, access_token=access_token)
