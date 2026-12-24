"""Security dashboard, delivery tracking, alerts, and daily visitor report business rules."""

from datetime import date, datetime, timezone
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.security_ops import (
    AlertStatus,
    DailyVisitorReportResponse,
    DeliveryCreate,
    DeliveryResponse,
    DeliveryStatus,
    DeliveryStatusUpdate,
    SecurityAlertCreate,
    SecurityAlertResponse,
    SecurityAlertStatusUpdate,
    SecurityDashboardSummary,
)
from app.schemas.visitor import VisitorCategory, VisitorStatus
from app.schemas.platform import WorkflowTriggerEvent
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification
from app.services.workflow_service import dispatch_domain_event


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def get_security_dashboard(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> SecurityDashboardSummary:
    """Compute live KPIs and recent gate activity for security guards and admins."""
    require_roles(
        actor,
        {UserRole.SECURITY, UserRole.ADMIN},
        "Only security personnel and administrators can view the security dashboard.",
    )
    today = datetime.now(timezone.utc).date()
    visitors, _ = repo.list_visitors(
        host_apartment_ids=None,
        visitor_status=None,
        limit=100,
        offset=0,
        access_token=access_token,
    )
    deliveries = repo.list_deliveries(
        apartment_ids=None, limit=100, access_token=access_token
    )
    alerts = repo.list_security_alerts(limit=50, access_token=access_token)
    logs = repo.list_visitor_gate_logs(limit=15, access_token=access_token)

    visitors_today = [
        v
        for v in visitors
        if _ensure_utc(v.expected_at).date() == today
        or _ensure_utc(v.created_at).date() == today
        or (v.checked_in_at and _ensure_utc(v.checked_in_at).date() == today)
    ]
    currently_inside = [v for v in visitors if v.status == VisitorStatus.CHECKED_IN]
    expected = [
        v
        for v in visitors
        if v.status in (VisitorStatus.PENDING, VisitorStatus.APPROVED)
        and _ensure_utc(v.expiry_at) > datetime.now(timezone.utc)
    ]
    pending = [v for v in visitors if v.status == VisitorStatus.PENDING]
    delivery_visitors_today = [
        v for v in visitors_today if v.visitor_category == VisitorCategory.DELIVERY
    ]
    deliveries_today = [
        d for d in deliveries if _ensure_utc(d.received_at).date() == today
    ]
    active_deliveries = [
        d
        for d in deliveries
        if d.status in (DeliveryStatus.AT_GATE, DeliveryStatus.NOTIFIED)
    ]
    open_alerts = [
        a for a in alerts if a.status in (AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED)
    ]

    return SecurityDashboardSummary(
        total_visitors_today=len(visitors_today),
        currently_inside_visitors=len(currently_inside),
        expected_visitors=len(expected),
        pending_visitor_approvals=len(pending),
        delivery_entries_today=len(delivery_visitors_today) + len(deliveries_today),
        active_deliveries_at_gate=len(active_deliveries),
        open_security_alerts=len(open_alerts),
        recent_gate_activities=logs,
    )


def register_delivery(
    actor: CurrentUserResponse,
    payload: DeliveryCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> DeliveryResponse:
    """Record a food/grocery/courier/medicine delivery and notify apartment residents."""
    require_roles(
        actor,
        {UserRole.SECURITY, UserRole.ADMIN},
        "Only security personnel and admins can log gate deliveries.",
    )
    apt_id = str(payload.apartment_id)
    delivery = repo.create_delivery(
        apartment_id=apt_id,
        resident_name=payload.resident_name.strip() if payload.resident_name else None,
        delivery_type=payload.delivery_type,
        vendor_or_carrier=payload.vendor_or_carrier.strip(),
        courier_name=payload.courier_name.strip(),
        courier_mobile=payload.courier_mobile.strip() if payload.courier_mobile else None,
        tracking_reference=(
            payload.tracking_reference.strip() if payload.tracking_reference else None
        ),
        notes=payload.notes.strip() if payload.notes else None,
        recorded_by=actor.id,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="delivery_recorded",
        entity_type="delivery",
        entity_id=delivery.id,
        metadata={
            "apartment_id": apt_id,
            "delivery_type": payload.delivery_type.value,
            "vendor": payload.vendor_or_carrier.strip(),
        },
        access_token=access_token,
    )
    resident_ids = repo.list_resident_ids_for_apartment(apt_id, access_token)
    for rid in resident_ids:
        send_safe_notification(
            repo=repo,
            recipient_id=rid,
            event_type="delivery_arrived",
            title=f"Incoming {payload.delivery_type.value} delivery at gate",
            body=(
                f"{payload.vendor_or_carrier} delivery via {payload.courier_name} "
                "is waiting for collection / gate clearance."
            ),
            access_token=access_token,
        )
    if resident_ids:
        updated = repo.update_delivery_status(
            delivery.id, DeliveryStatus.NOTIFIED, access_token
        )
        if updated:
            return updated
    return delivery


def list_deliveries(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[DeliveryResponse]:
    """List deliveries scoped to own apartments for residents, or all for security/admin."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.SECURITY, UserRole.ADMIN},
        "Your role cannot access delivery records.",
    )
    apt_ids = (
        [apt.id for apt in actor.apartments]
        if actor.role == UserRole.RESIDENT
        else None
    )
    return repo.list_deliveries(apartment_ids=apt_ids, limit=60, access_token=access_token)


def update_delivery_status(
    actor: CurrentUserResponse,
    delivery_id: str,
    payload: DeliveryStatusUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> DeliveryResponse:
    """Update delivery collection status (security/admin or owning resident collecting)."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.SECURITY, UserRole.ADMIN},
        "Your role cannot update delivery status.",
    )
    existing = repo.get_delivery_by_id(delivery_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Delivery record not found.",
            error_code="DELIVERY_NOT_FOUND",
        )
    if actor.role == UserRole.RESIDENT:
        if not repo.is_active_resident_of(actor.id, existing.apartment_id, access_token):
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update deliveries belonging to your own apartment.",
                error_code="DELIVERY_ACCESS_DENIED",
            )
        if payload.status != DeliveryStatus.COLLECTED:
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Residents can only confirm delivery collection.",
                error_code="INVALID_DELIVERY_TRANSITION",
            )

    updated = repo.update_delivery_status(delivery_id, payload.status, access_token)
    repo.record_audit_log(
        actor_id=actor.id,
        action="delivery_status_updated",
        entity_type="delivery",
        entity_id=delivery_id,
        metadata={"status": payload.status.value},
        access_token=access_token,
    )
    return updated or existing


def create_security_alert(
    actor: CurrentUserResponse,
    payload: SecurityAlertCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> SecurityAlertResponse:
    """Report suspicious activity or emergency alert and notify all authorized admins."""
    require_roles(
        actor,
        {UserRole.SECURITY, UserRole.ADMIN},
        "Only security personnel and admins can create security alerts.",
    )
    alert = repo.create_security_alert(
        title=payload.title.strip(),
        description=payload.description.strip(),
        alert_type=payload.alert_type,
        severity=payload.severity,
        location=payload.location.strip(),
        reported_by=actor.id,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="security_alert_created",
        entity_type="security_alert",
        entity_id=alert.id,
        metadata={
            "alert_type": payload.alert_type.value,
            "severity": payload.severity.value,
            "location": payload.location.strip(),
        },
        access_token=access_token,
    )
    for admin_id in repo.list_admin_ids(access_token):
        send_safe_notification(
            repo=repo,
            recipient_id=admin_id,
            event_type="security_alert",
            title=f"[{payload.severity.value.upper()}] {payload.title.strip()}",
            body=f"{payload.location.strip()}: {payload.description.strip()}",
            access_token=access_token,
        )
    dispatch_domain_event(
        actor=actor,
        trigger_event=WorkflowTriggerEvent.EMERGENCY_INCIDENT_REPORTED,
        entity_type="security_alert",
        entity_id=alert.id,
        repo=repo,
        context={
            "title": alert.title,
            "severity": alert.severity.value,
            "location": alert.location,
            "skip_notify": True,
        },
        access_token=access_token,
    )
    return alert


def list_security_alerts(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[SecurityAlertResponse]:
    """List security incidents (security and admin only)."""
    require_roles(
        actor,
        {UserRole.SECURITY, UserRole.ADMIN},
        "Only security personnel and admins can view security alerts.",
    )
    return repo.list_security_alerts(limit=50, access_token=access_token)


def update_security_alert_status(
    actor: CurrentUserResponse,
    alert_id: str,
    payload: SecurityAlertStatusUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> SecurityAlertResponse:
    """Acknowledge or resolve a security alert (security and admin only)."""
    require_roles(
        actor,
        {UserRole.SECURITY, UserRole.ADMIN},
        "Only security personnel and admins can update security alerts.",
    )
    existing = repo.get_security_alert_by_id(alert_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Security alert not found.",
            error_code="SECURITY_ALERT_NOT_FOUND",
        )
    updated = repo.update_security_alert_status(
        alert_id=alert_id,
        new_status=payload.status,
        resolved_by=actor.id if payload.status == AlertStatus.RESOLVED else None,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="security_alert_updated",
        entity_type="security_alert",
        entity_id=alert_id,
        metadata={"status": payload.status.value},
        access_token=access_token,
    )
    return updated or existing


def generate_daily_visitor_report(
    actor: CurrentUserResponse,
    target_date: date,
    repo: DataRepository,
    access_token: str | None = None,
) -> DailyVisitorReportResponse:
    """Generate an authorized daily visitor activity & category report."""
    require_roles(
        actor,
        {UserRole.SECURITY, UserRole.ADMIN},
        "Only security personnel and authorized administrators can generate visitor reports.",
    )
    all_visitors, _ = repo.list_visitors(
        host_apartment_ids=None,
        visitor_status=None,
        limit=100,
        offset=0,
        access_token=access_token,
    )
    matched = [
        v
        for v in all_visitors
        if _ensure_utc(v.expected_at).date() == target_date
        or _ensure_utc(v.created_at).date() == target_date
        or (v.checked_in_at and _ensure_utc(v.checked_in_at).date() == target_date)
    ]
    by_category: dict[str, int] = {}
    for v in matched:
        cat = v.visitor_category.value
        by_category[cat] = by_category.get(cat, 0) + 1

    return DailyVisitorReportResponse(
        report_date=target_date.isoformat(),
        total_visitors=len(matched),
        checked_in_count=sum(1 for v in matched if v.status == VisitorStatus.CHECKED_IN),
        checked_out_count=sum(1 for v in matched if v.status == VisitorStatus.CHECKED_OUT),
        pending_count=sum(1 for v in matched if v.status == VisitorStatus.PENDING),
        approved_count=sum(1 for v in matched if v.status == VisitorStatus.APPROVED),
        rejected_count=sum(1 for v in matched if v.status == VisitorStatus.REJECTED),
        by_category=by_category,
        visitors=matched,
    )
