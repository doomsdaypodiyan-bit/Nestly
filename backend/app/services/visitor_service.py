"""Visitor registration, resident approval, and security gate business rules."""

from datetime import datetime, timezone
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.visitor import (
    VisitorApprovalRequest,
    VisitorCreate,
    VisitorEntryLogResponse,
    VisitorListResponse,
    VisitorResponse,
    VisitorStatus,
)
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def register_visitor(
    actor: CurrentUserResponse,
    payload: VisitorCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> VisitorResponse:
    """Register a visitor request (security/admin for any unit; resident for own unit)."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.SECURITY, UserRole.ADMIN},
        "Your role cannot register visitors.",
    )
    apt_id = str(payload.host_apartment_id)
    if actor.role == UserRole.RESIDENT and not repo.is_active_resident_of(
        actor.id, apt_id, access_token
    ):
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Residents can only register visitors for their own active apartment.",
            error_code="APARTMENT_ACCESS_DENIED",
        )
    visitor = repo.create_visitor(
        host_apartment_id=apt_id,
        visitor_name=payload.visitor_name,
        purpose=payload.purpose,
        expected_at=payload.expected_at,
        expiry_at=payload.expiry_at,
        created_by=actor.id,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="visitor_registered",
        entity_type="visitor",
        entity_id=visitor.id,
        metadata={"host_apartment_id": apt_id},
        access_token=access_token,
    )
    for host_resident_id in repo.list_resident_ids_for_apartment(apt_id, access_token):
        send_safe_notification(
            repo=repo,
            recipient_id=host_resident_id,
            event_type="visitor_approval_requested",
            title="Visitor approval requested",
            body=f"{visitor.visitor_name} ({visitor.purpose}) is awaiting your approval.",
            access_token=access_token,
        )
    return visitor


def list_visitors(
    actor: CurrentUserResponse,
    repo: DataRepository,
    visitor_status: VisitorStatus | None = None,
    limit: int = 20,
    offset: int = 0,
    access_token: str | None = None,
) -> VisitorListResponse:
    """List visitors scoped to host apartments for residents, or all for security/admin."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.SECURITY, UserRole.ADMIN},
        "Your role does not have permission to view visitor records.",
    )
    host_ids = (
        [apt.id for apt in actor.apartments]
        if actor.role == UserRole.RESIDENT
        else None
    )
    items, total = repo.list_visitors(
        host_apartment_ids=host_ids,
        visitor_status=visitor_status,
        limit=limit,
        offset=offset,
        access_token=access_token,
    )
    return VisitorListResponse(items=items, total=total, limit=limit, offset=offset)


def decide_visitor_approval(
    actor: CurrentUserResponse,
    visitor_id: str,
    payload: VisitorApprovalRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> VisitorResponse:
    """Only an authenticated resident of the host apartment can approve or reject."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only an authenticated resident of the host apartment can approve or reject visitors.",
    )
    visitor = repo.get_visitor_by_id(visitor_id, access_token)
    if visitor is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visitor request not found.",
            error_code="VISITOR_NOT_FOUND",
        )
    if not repo.is_active_resident_of(actor.id, visitor.host_apartment_id, access_token):
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not an active resident of this visitor's host apartment.",
            error_code="VISITOR_ACCESS_DENIED",
        )
    if visitor.status in (
        VisitorStatus.CHECKED_IN,
        VisitorStatus.CHECKED_OUT,
        VisitorStatus.CANCELLED,
    ):
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot change approval when visitor is '{visitor.status.value}'.",
            error_code="INVALID_VISITOR_STATE",
        )
    if _ensure_utc(visitor.expiry_at) <= datetime.now(timezone.utc):
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Visitor pass has expired.",
            error_code="VISITOR_EXPIRED",
        )

    updated = repo.record_visitor_approval(
        visitor_id=visitor_id,
        resident_id=actor.id,
        decision=payload.decision,
        expires_at=visitor.expiry_at,
        note=payload.note,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action=f"visitor_{payload.decision.value}",
        entity_type="visitor",
        entity_id=visitor_id,
        metadata={"decision": payload.decision.value},
        access_token=access_token,
    )
    if visitor.created_by != actor.id:
        send_safe_notification(
            repo=repo,
            recipient_id=visitor.created_by,
            event_type=f"visitor_{payload.decision.value}",
            title=f"Visitor {payload.decision.value}",
            body=f"Resident {payload.decision.value} entry for {visitor.visitor_name}.",
            access_token=access_token,
        )
    return updated


def record_visitor_entry(
    actor: CurrentUserResponse,
    visitor_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> VisitorEntryLogResponse:
    """Verify resident approval and expiry before security logs gate entry."""
    require_roles(
        actor,
        {UserRole.SECURITY},
        "Only security personnel can record gate entry.",
    )
    visitor = repo.get_visitor_by_id(visitor_id, access_token)
    if visitor is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visitor request not found.",
            error_code="VISITOR_NOT_FOUND",
        )
    if visitor.status != VisitorStatus.APPROVED:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Entry denied: visitor approval status is '{visitor.status.value}'.",
            error_code="VISITOR_NOT_AUTHORIZED",
        )
    if _ensure_utc(visitor.expiry_at) <= datetime.now(timezone.utc):
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Entry denied: visitor approval has expired.",
            error_code="VISITOR_EXPIRED",
        )
    log = repo.record_visitor_gate_event(
        visitor_id=visitor_id,
        guard_profile_id=actor.id,
        event_type="entry",
        new_visitor_status=VisitorStatus.CHECKED_IN,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="visitor_gate_entry",
        entity_type="visitor",
        entity_id=visitor_id,
        metadata={"event_type": "entry"},
        access_token=access_token,
    )
    for host_resident_id in repo.list_resident_ids_for_apartment(visitor.host_apartment_id, access_token):
        send_safe_notification(
            repo=repo,
            recipient_id=host_resident_id,
            event_type="visitor_checked_in",
            title="Visitor checked in at gate",
            body=f"{visitor.visitor_name} entered the community.",
            access_token=access_token,
        )
    return log


def record_visitor_exit(
    actor: CurrentUserResponse,
    visitor_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> VisitorEntryLogResponse:
    """Record gate exit for a currently checked-in visitor (security only)."""
    require_roles(
        actor,
        {UserRole.SECURITY},
        "Only security personnel can record gate exit.",
    )
    visitor = repo.get_visitor_by_id(visitor_id, access_token)
    if visitor is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visitor request not found.",
            error_code="VISITOR_NOT_FOUND",
        )
    if visitor.status != VisitorStatus.CHECKED_IN:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Exit cannot be logged when visitor status is '{visitor.status.value}'.",
            error_code="INVALID_VISITOR_STATE",
        )
    log = repo.record_visitor_gate_event(
        visitor_id=visitor_id,
        guard_profile_id=actor.id,
        event_type="exit",
        new_visitor_status=VisitorStatus.CHECKED_OUT,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="visitor_gate_exit",
        entity_type="visitor",
        entity_id=visitor_id,
        metadata={"event_type": "exit"},
        access_token=access_token,
    )
    return log
