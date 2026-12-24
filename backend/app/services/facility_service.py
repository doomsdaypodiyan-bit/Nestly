"""Facility catalogue, real-time availability slots, booking workflow, and admin controls."""

from datetime import date, datetime, time, timedelta, timezone
from uuid import uuid4
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.facility import (
    BookingCreate,
    BookingDecisionRequest,
    BookingListResponse,
    BookingResponse,
    BookingStatus,
    FacilityAvailabilityResponse,
    FacilityCreate,
    FacilityResponse,
    FacilityUpdate,
    FacilityWeeklyAvailabilityResponse,
    TimeSlotSummary,
    WeeklyAvailabilityDay,
)
from app.schemas.platform import WorkflowTriggerEvent
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification
from app.services.workflow_service import dispatch_domain_event


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_hhmm(value: str) -> time:
    hour_str, min_str = value.split(":", 1)
    return time(hour=int(hour_str), minute=int(min_str))


def _compute_slots_for_day(
    facility: FacilityResponse,
    target_date: date,
    bookings: list[BookingResponse],
) -> tuple[bool, list[TimeSlotSummary]]:
    date_str = target_date.isoformat()
    is_blocked = date_str in (facility.blocked_dates or [])
    open_t = _parse_hhmm(facility.opening_hours.get("open", "06:00"))
    close_t = _parse_hhmm(facility.opening_hours.get("close", "22:00"))
    step = timedelta(minutes=max(15, facility.booking_duration_minutes))

    cursor = datetime.combine(target_date, open_t, tzinfo=timezone.utc)
    close_dt = datetime.combine(target_date, close_t, tzinfo=timezone.utc)
    now_utc = datetime.now(timezone.utc)
    slots: list[TimeSlotSummary] = []

    while cursor + step <= close_dt:
        slot_end = cursor + step
        reason: str | None = None
        available = True
        if is_blocked or not facility.active:
            available = False
            reason = "Date blocked by management" if is_blocked else "Facility inactive"
        elif slot_end <= now_utc:
            available = False
            reason = "Past slot"
        else:
            for b in bookings:
                b_start = _ensure_utc(b.start_at)
                b_end = _ensure_utc(b.end_at)
                if b_start < slot_end and b_end > cursor:
                    available = False
                    reason = (
                        "Pending approval"
                        if b.status == BookingStatus.PENDING_APPROVAL
                        else "Reserved"
                    )
                    break

        slots.append(
            TimeSlotSummary(
                start_at=cursor,
                end_at=slot_end,
                label=f"{cursor.strftime('%H:%M')}–{slot_end.strftime('%H:%M')} UTC",
                available=available,
                status_reason=reason,
            )
        )
        cursor = slot_end

    return is_blocked, slots


def list_facilities(
    repo: DataRepository,
    include_inactive: bool = False,
    access_token: str | None = None,
) -> list[FacilityResponse]:
    """Return community facilities."""
    return repo.list_facilities(include_inactive=include_inactive, access_token=access_token)


def create_facility(
    actor: CurrentUserResponse,
    payload: FacilityCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> FacilityResponse:
    """Create a new community facility (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can create facilities.")
    fac = repo.create_facility(payload=payload, access_token=access_token)
    repo.record_audit_log(
        actor_id=actor.id,
        action="facility_created",
        entity_type="facility",
        entity_id=fac.id,
        metadata={"name": fac.name},
        access_token=access_token,
    )
    return fac


def update_facility(
    actor: CurrentUserResponse,
    facility_id: str,
    payload: FacilityUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> FacilityResponse:
    """Update facility hours, rules, blocked dates, charges, or status (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can update facilities.")
    existing = repo.get_facility_by_id(facility_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
            error_code="FACILITY_NOT_FOUND",
        )
    updated = repo.update_facility(facility_id=facility_id, payload=payload, access_token=access_token)
    repo.record_audit_log(
        actor_id=actor.id,
        action="facility_updated",
        entity_type="facility",
        entity_id=facility_id,
        metadata={"name": updated.name if updated else existing.name},
        access_token=access_token,
    )
    return updated or existing


def delete_facility(
    actor: CurrentUserResponse,
    facility_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> dict[str, str]:
    """Deactivate/remove a facility from active booking (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can remove facilities.")
    existing = repo.get_facility_by_id(facility_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
            error_code="FACILITY_NOT_FOUND",
        )
    repo.update_facility(
        facility_id=facility_id,
        payload=FacilityUpdate(active=False),
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="facility_deactivated",
        entity_type="facility",
        entity_id=facility_id,
        metadata={"name": existing.name},
        access_token=access_token,
    )
    return {"status": "deactivated", "id": facility_id}


def get_facility_availability(
    facility_id: str,
    target_date: date,
    repo: DataRepository,
    access_token: str | None = None,
) -> FacilityAvailabilityResponse:
    """Return facility metadata, confirmed bookings, and computed time slots for a UTC date."""
    facility = repo.get_facility_by_id(facility_id, access_token)
    if facility is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
            error_code="FACILITY_NOT_FOUND",
        )
    window_start = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
    window_end = window_start + timedelta(days=1)
    confirmed = repo.list_confirmed_bookings_for_window(
        facility_id=facility_id,
        window_start=window_start,
        window_end=window_end,
        access_token=access_token,
    )
    is_blocked, slots = _compute_slots_for_day(facility, target_date, confirmed)
    return FacilityAvailabilityResponse(
        facility=facility,
        date=target_date.isoformat(),
        is_blocked_date=is_blocked,
        confirmed_bookings=confirmed,
        time_slots=slots,
    )


def get_facility_weekly_availability(
    facility_id: str,
    start_date: date,
    repo: DataRepository,
    access_token: str | None = None,
) -> FacilityWeeklyAvailabilityResponse:
    """Compute 7-day facility availability from database bookings and blocked dates."""
    facility = repo.get_facility_by_id(facility_id, access_token)
    if facility is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
            error_code="FACILITY_NOT_FOUND",
        )
    days: list[WeeklyAvailabilityDay] = []
    for offset in range(7):
        d = start_date + timedelta(days=offset)
        w_start = datetime.combine(d, time.min, tzinfo=timezone.utc)
        w_end = w_start + timedelta(days=1)
        day_bookings = repo.list_confirmed_bookings_for_window(
            facility_id=facility_id,
            window_start=w_start,
            window_end=w_end,
            access_token=access_token,
        )
        is_blocked, slots = _compute_slots_for_day(facility, d, day_bookings)
        avail_count = sum(1 for s in slots if s.available)
        days.append(
            WeeklyAvailabilityDay(
                date=d.isoformat(),
                is_blocked_date=is_blocked,
                available_slots=avail_count,
                total_slots=len(slots),
                booked_count=len(day_bookings),
            )
        )
    return FacilityWeeklyAvailabilityResponse(
        facility=facility,
        start_date=start_date.isoformat(),
        days=days,
    )


def create_booking(
    actor: CurrentUserResponse,
    payload: BookingCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> BookingResponse:
    """Validate hours, duration, capacity, advance window, blocked dates, and overlap before persisting."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only residents can create facility bookings.",
    )
    facility_id = str(payload.facility_id)
    facility = repo.get_facility_by_id(facility_id, access_token)
    if facility is None or not facility.active:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active facility not found.",
            error_code="FACILITY_NOT_FOUND",
        )

    if payload.participants_count > facility.capacity:
        raise ApiError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Participants ({payload.participants_count}) exceed facility capacity ({facility.capacity}).",
            error_code="CAPACITY_EXCEEDED",
        )

    start_utc = _ensure_utc(payload.start_at)
    end_utc = _ensure_utc(payload.end_at)
    if start_utc.date() != end_utc.date():
        raise ApiError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bookings must start and end on the same calendar day.",
            error_code="INVALID_BOOKING_WINDOW",
        )

    if start_utc.date().isoformat() in (facility.blocked_dates or []):
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Selected date is blocked for maintenance or community events.",
            error_code="DATE_BLOCKED",
        )

    today_utc = datetime.now(timezone.utc).date()
    days_ahead = (start_utc.date() - today_utc).days
    if days_ahead < 0 or days_ahead > facility.max_advance_days:
        raise ApiError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Bookings must be between today and {facility.max_advance_days} days in advance.",
            error_code="ADVANCE_WINDOW_EXCEEDED",
        )

    duration_minutes = (end_utc - start_utc).total_seconds() / 60.0
    if duration_minutes > facility.booking_duration_minutes:
        raise ApiError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Booking duration ({int(duration_minutes)} min) exceeds maximum "
                f"{facility.booking_duration_minutes} min for {facility.name}."
            ),
            error_code="DURATION_LIMIT_EXCEEDED",
        )

    open_t = _parse_hhmm(facility.opening_hours.get("open", "06:00"))
    close_t = _parse_hhmm(facility.opening_hours.get("close", "22:00"))
    if start_utc.time() < open_t or end_utc.time() > close_t:
        raise ApiError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"{facility.name} is only open between "
                f"{open_t.strftime('%H:%M')} and {close_t.strftime('%H:%M')} UTC."
            ),
            error_code="OUTSIDE_OPENING_HOURS",
        )

    conflicts = repo.list_confirmed_bookings_for_window(
        facility_id=facility_id,
        window_start=start_utc,
        window_end=end_utc,
        access_token=access_token,
    )
    if conflicts:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Selected time slot overlaps an existing booking.",
            error_code="BOOKING_CONFLICT",
        )

    initial_status = (
        BookingStatus.PENDING_APPROVAL
        if facility.requires_approval
        else BookingStatus.CONFIRMED
    )
    booking_ref = f"BKG-{uuid4().hex[:6].upper()}"
    booking = repo.create_booking(
        facility_id=facility_id,
        resident_id=actor.id,
        start_at=start_utc,
        end_at=end_utc,
        purpose=payload.purpose.strip() if payload.purpose else None,
        participants_count=payload.participants_count,
        booking_reference=booking_ref,
        initial_status=initial_status,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="facility_booking_created",
        entity_type="booking",
        entity_id=booking.id,
        metadata={
            "facility_id": facility_id,
            "status": initial_status.value,
            "booking_reference": booking_ref,
        },
        access_token=access_token,
    )
    if initial_status == BookingStatus.PENDING_APPROVAL:
        send_safe_notification(
            repo=repo,
            recipient_id=actor.id,
            event_type="booking_pending_approval",
            title=f"Booking submitted ({booking_ref}): {facility.name}",
            body=f"Your request for {start_utc.strftime('%Y-%m-%d %H:%M')} UTC is awaiting admin approval.",
            channel="in_app",
            access_token=access_token,
        )
        for admin_id in repo.list_admin_ids(access_token):
            send_safe_notification(
                repo=repo,
                recipient_id=admin_id,
                event_type="booking_approval_requested",
                title=f"Facility approval needed: {facility.name}",
                body=f"Booking {booking_ref} for {start_utc.strftime('%Y-%m-%d %H:%M')} UTC requires review.",
                channel="in_app",
                access_token=access_token,
            )
    else:
        send_safe_notification(
            repo=repo,
            recipient_id=actor.id,
            event_type="booking_confirmed",
            title=f"Booking confirmed ({booking_ref}): {facility.name}",
            body=f"Reserved {start_utc.strftime('%Y-%m-%d %H:%M')}–{end_utc.strftime('%H:%M')} UTC.",
            channel="in_app",
            access_token=access_token,
        )
        send_safe_notification(
            repo=repo,
            recipient_id=actor.id,
            event_type="booking_confirmed",
            title=f"Booking confirmation (Email Sink): {facility.name}",
            body=f"Reference {booking_ref}: {start_utc.strftime('%Y-%m-%d %H:%M')}–{end_utc.strftime('%H:%M')} UTC.",
            channel="email_sink",
            access_token=access_token,
        )
    dispatch_domain_event(
        actor=actor,
        trigger_event=WorkflowTriggerEvent.BOOKING_CREATED,
        entity_type="booking",
        entity_id=booking.id,
        repo=repo,
        context={"facility_name": facility.name, "booking_reference": booking_ref, "skip_notify": True},
        access_token=access_token,
    )
    return booking


def decide_booking_approval(
    actor: CurrentUserResponse,
    booking_id: str,
    payload: BookingDecisionRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> BookingResponse:
    """Allow admin to approve or reject a booking awaiting approval."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can approve or reject facility bookings.",
    )
    existing = repo.get_booking_by_id(booking_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
            error_code="BOOKING_NOT_FOUND",
        )
    if existing.status != BookingStatus.PENDING_APPROVAL:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Booking is '{existing.status.value}' and cannot be reviewed.",
            error_code="INVALID_BOOKING_STATE",
        )
    new_status = (
        BookingStatus.CONFIRMED if payload.decision == "approved" else BookingStatus.REJECTED
    )
    updated = repo.review_booking(
        booking_id=booking_id,
        new_status=new_status,
        reviewed_by=actor.id,
        approval_note=payload.note.strip() if payload.note else None,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action=f"facility_booking_{payload.decision}",
        entity_type="booking",
        entity_id=booking_id,
        metadata={"decision": payload.decision},
        access_token=access_token,
    )
    send_safe_notification(
        repo=repo,
        recipient_id=existing.resident_id,
        event_type=f"booking_{payload.decision}",
        title=f"Booking {payload.decision}: {existing.facility_name or 'Facility'}",
        body=(
            f"Booking {existing.booking_reference or booking_id[:8]} was {payload.decision}."
            + (f" Note: {payload.note}" if payload.note else "")
        ),
        channel="in_app",
        access_token=access_token,
    )
    return updated or existing


def list_bookings(
    actor: CurrentUserResponse,
    repo: DataRepository,
    limit: int = 20,
    offset: int = 0,
    access_token: str | None = None,
) -> BookingListResponse:
    """List own bookings for residents or all bookings for admins."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot view facility bookings.",
    )
    scoped_resident = actor.id if actor.role == UserRole.RESIDENT else None
    items, total = repo.list_bookings(
        resident_id=scoped_resident,
        limit=limit,
        offset=offset,
        access_token=access_token,
    )
    return BookingListResponse(items=items, total=total, limit=limit, offset=offset)


def cancel_booking(
    actor: CurrentUserResponse,
    booking_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> BookingResponse:
    """Cancel a booking while enforcing resident ownership and cancellation window policy."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot cancel facility bookings.",
    )
    existing = repo.get_booking_by_id(booking_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
            error_code="BOOKING_NOT_FOUND",
        )
    if actor.role == UserRole.RESIDENT and existing.resident_id != actor.id:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot cancel another resident's booking.",
            error_code="BOOKING_ACCESS_DENIED",
        )
    if existing.status in (BookingStatus.CANCELLED, BookingStatus.REJECTED, BookingStatus.COMPLETED):
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Booking is already {existing.status.value}.",
            error_code="ALREADY_CANCELLED",
        )

    if actor.role == UserRole.RESIDENT:
        facility = repo.get_facility_by_id(existing.facility_id, access_token)
        min_hours = facility.min_cancel_hours if facility else 2
        if min_hours > 0:
            cutoff = _ensure_utc(existing.start_at) - timedelta(hours=min_hours)
            if datetime.now(timezone.utc) > cutoff:
                raise ApiError(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cancellations must be made at least {min_hours} hour(s) before start time.",
                    error_code="CANCELLATION_WINDOW_CLOSED",
                )

    updated = repo.cancel_booking(booking_id, access_token)
    dispatch_domain_event(
        actor=actor,
        trigger_event=WorkflowTriggerEvent.BOOKING_CANCELLED,
        entity_type="booking",
        entity_id=booking_id,
        repo=repo,
        context={"facility_name": existing.facility_name or "Facility", "skip_notify": True},
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="facility_booking_cancelled",
        entity_type="booking",
        entity_id=booking_id,
        metadata={},
        access_token=access_token,
    )
    send_safe_notification(
        repo=repo,
        recipient_id=existing.resident_id,
        event_type="booking_cancelled",
        title=f"Booking cancelled: {existing.facility_name or 'Facility'}",
        body=f"Reservation {existing.booking_reference or booking_id[:8]} for {existing.start_at.isoformat()} was cancelled.",
        access_token=access_token,
    )
    return updated or existing


def send_booking_reminder(
    actor: CurrentUserResponse,
    booking_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> dict[str, str]:
    """Send a reminder notification for a confirmed booking (owner resident or admin)."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot send booking reminders.",
    )
    existing = repo.get_booking_by_id(booking_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
            error_code="BOOKING_NOT_FOUND",
        )
    if actor.role == UserRole.RESIDENT and existing.resident_id != actor.id:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot trigger reminders for another resident's booking.",
            error_code="BOOKING_ACCESS_DENIED",
        )
    if existing.status != BookingStatus.CONFIRMED:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Reminders can only be sent for confirmed bookings.",
            error_code="BOOKING_NOT_CONFIRMED",
        )
    repo.mark_booking_reminder_sent(booking_id, access_token)
    send_safe_notification(
        repo=repo,
        recipient_id=existing.resident_id,
        event_type="booking_reminder",
        title=f"Upcoming booking reminder: {existing.facility_name or 'Facility'}",
        body=f"Reminder for booking {existing.booking_reference or booking_id[:8]} starting {existing.start_at.isoformat()}.",
        channel="email_sink",
        access_token=access_token,
    )
    return {"status": "reminder_recorded", "channel": "email_sink", "booking_id": booking_id}
