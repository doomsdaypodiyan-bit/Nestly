"""Visitor registration, duplicate-entry prevention, resident approval, and gate rules."""

from datetime import date, datetime, timezone
from uuid import uuid4
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.visitor import (
    VisitorApprovalRequest,
    VisitorCategory,
    VisitorCreate,
    VisitorEntryLogResponse,
    VisitorListResponse,
    VisitorResponse,
    VisitorStatus,
)
from app.schemas.platform import WorkflowTriggerEvent
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification
from app.services.workflow_service import dispatch_domain_event


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def register_visitor(
    actor: CurrentUserResponse,
    payload: VisitorCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> VisitorResponse:
    """Register a visitor request, preventing duplicate active inside entries."""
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

    # Prevent registering a duplicate entry for someone currently checked in at the same unit
    active_inside, _ = repo.list_visitors(
        host_apartment_ids=[apt_id],
        visitor_status=VisitorStatus.CHECKED_IN,
        limit=50,
        offset=0,
        access_token=access_token,
    )
    target_name = payload.visitor_name.strip().lower()
    for existing in active_inside:
        same_name = existing.visitor_name.strip().lower() == target_name
        same_phone = bool(
            payload.mobile_number
            and existing.mobile_number
            and existing.mobile_number.strip() == payload.mobile_number.strip()
        )
        if same_name or same_phone:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{existing.visitor_name} already has an active checked-in entry for this unit.",
                error_code="DUPLICATE_ACTIVE_ENTRY",
            )

    entry_ref = f"NST-{uuid4().hex[:6].upper()}"
    visitor = repo.create_visitor(
        host_apartment_id=apt_id,
        visitor_name=payload.visitor_name,
        purpose=payload.purpose,
        expected_at=payload.expected_at,
        expiry_at=payload.expiry_at,
        created_by=actor.id,
        mobile_number=payload.mobile_number,
        visitor_category=payload.visitor_category,
        resident_name=payload.resident_name,
        vehicle_number=payload.vehicle_number,
        photo_url=payload.photo_url,
        entry_reference=entry_ref,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="visitor_registered",
        entity_type="visitor",
        entity_id=visitor.id,
        metadata={
            "host_apartment_id": apt_id,
            "category": payload.visitor_category.value,
            "entry_reference": entry_ref,
        },
        access_token=access_token,
    )
    for host_resident_id in repo.list_resident_ids_for_apartment(apt_id, access_token):
        send_safe_notification(
            repo=repo,
            recipient_id=host_resident_id,
            event_type="visitor_approval_requested",
            title=f"Visitor approval requested ({entry_ref})",
            body=f"{visitor.visitor_name} ({visitor.visitor_category.value}: {visitor.purpose}) awaits your approval.",
            access_token=access_token,
        )
    host_ids = repo.list_resident_ids_for_apartment(apt_id, access_token)
    dispatch_domain_event(
        actor=actor,
        trigger_event=WorkflowTriggerEvent.VISITOR_REGISTERED,
        entity_type="visitor",
        entity_id=visitor.id,
        repo=repo,
        context={
            "visitor_name": visitor.visitor_name,
            "host_resident_id": host_ids[0] if host_ids else None,
            "skip_notify": True,
        },
        access_token=access_token,
    )
    return visitor


def list_visitors(
    actor: CurrentUserResponse,
    repo: DataRepository,
    visitor_status: VisitorStatus | None = None,
    visitor_category: VisitorCategory | None = None,
    search_query: str | None = None,
    target_date: date | None = None,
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
    has_client_filters = bool(visitor_category or (search_query and search_query.strip()) or target_date)
    fetch_limit = 100 if has_client_filters else limit
    fetch_offset = 0 if has_client_filters else offset

    items, total = repo.list_visitors(
        host_apartment_ids=host_ids,
        visitor_status=visitor_status,
        limit=fetch_limit,
        offset=fetch_offset,
        access_token=access_token,
    )

    if has_client_filters:
        needle = (search_query or "").strip().lower()
        filtered: list[VisitorResponse] = []
        for item in items:
            if visitor_category and item.visitor_category != visitor_category:
                continue
            if target_date and _ensure_utc(item.expected_at).date() != target_date:
                continue
            if needle:
                haystack = " ".join(
                    [
                        item.visitor_name or "",
                        item.resident_name or "",
                        item.apartment_label or "",
                        item.mobile_number or "",
                        item.entry_reference or "",
                        item.vehicle_number or "",
                        item.purpose or "",
                    ]
                ).lower()
                if needle not in haystack:
                    continue
            filtered.append(item)
        total = len(filtered)
        items = filtered[offset : offset + limit]

    return VisitorListResponse(items=items, total=total, limit=limit, offset=offset)


def list_gate_logs(
    actor: CurrentUserResponse,
    repo: DataRepository,
    limit: int = 30,
    access_token: str | None = None,
) -> list[VisitorEntryLogResponse]:
    """Return recent gate entry/exit logs for security and admin."""
    require_roles(
        actor,
        {UserRole.SECURITY, UserRole.ADMIN},
        "Only security personnel and admins can view gate activity logs.",
    )
    return repo.list_visitor_gate_logs(limit=limit, access_token=access_token)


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
            body=f"Resident {payload.decision.value} entry for {visitor.visitor_name} ({visitor.entry_reference or visitor_id[:8]}).",
            access_token=access_token,
        )
    if payload.decision.value == "approved":
        dispatch_domain_event(
            actor=actor,
            trigger_event=WorkflowTriggerEvent.VISITOR_APPROVED,
            entity_type="visitor",
            entity_id=visitor_id,
            repo=repo,
            context={"visitor_name": visitor.visitor_name, "skip_notify": True},
            access_token=access_token,
        )
    return updated


def record_visitor_entry(
    actor: CurrentUserResponse,
    visitor_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> VisitorEntryLogResponse:
    """Verify resident approval, expiry, and no duplicate active entry before logging gate entry."""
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
    if visitor.status == VisitorStatus.CHECKED_IN:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Visitor is already checked in inside the community.",
            error_code="DUPLICATE_ACTIVE_ENTRY",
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
        metadata={"event_type": "entry", "entry_reference": visitor.entry_reference},
        access_token=access_token,
    )
    for host_resident_id in repo.list_resident_ids_for_apartment(visitor.host_apartment_id, access_token):
        send_safe_notification(
            repo=repo,
            recipient_id=host_resident_id,
            event_type="visitor_checked_in",
            title="Visitor checked in at gate",
            body=f"{visitor.visitor_name} entered the community ({visitor.entry_reference or 'verified pass'}).",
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
