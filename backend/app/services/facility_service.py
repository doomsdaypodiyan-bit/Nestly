"""Facility catalogue, availability, and conflict-checked booking rules."""

from datetime import date, datetime, time, timedelta, timezone
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.facility import (
    BookingCreate,
    BookingListResponse,
    BookingResponse,
    BookingStatus,
    FacilityAvailabilityResponse,
    FacilityResponse,
)
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_hhmm(value: str) -> time:
    hour_str, min_str = value.split(":", 1)
    return time(hour=int(hour_str), minute=int(min_str))


def list_facilities(
    repo: DataRepository,
    access_token: str | None = None,
) -> list[FacilityResponse]:
    """Return active community facilities."""
    return repo.list_facilities(access_token)


def get_facility_availability(
    facility_id: str,
    target_date: date,
    repo: DataRepository,
    access_token: str | None = None,
) -> FacilityAvailabilityResponse:
    """Return facility metadata and confirmed bookings for the requested UTC date."""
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
    return FacilityAvailabilityResponse(
        facility=facility,
        date=target_date.isoformat(),
        confirmed_bookings=confirmed,
    )


def create_booking(
    actor: CurrentUserResponse,
    payload: BookingCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> BookingResponse:
    """Validate hours, duration, and overlap before persisting a facility booking."""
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

    start_utc = _ensure_utc(payload.start_at)
    end_utc = _ensure_utc(payload.end_at)
    if start_utc.date() != end_utc.date():
        raise ApiError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bookings must start and end on the same calendar day.",
            error_code="INVALID_BOOKING_WINDOW",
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
            detail="Selected time slot overlaps an existing confirmed booking.",
            error_code="BOOKING_CONFLICT",
        )

    booking = repo.create_booking(
        facility_id=facility_id,
        resident_id=actor.id,
        start_at=start_utc,
        end_at=end_utc,
        purpose=payload.purpose.strip() if payload.purpose else None,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="facility_booking_created",
        entity_type="booking",
        entity_id=booking.id,
        metadata={"facility_id": facility_id},
        access_token=access_token,
    )
    send_safe_notification(
        repo=repo,
        recipient_id=actor.id,
        event_type="booking_confirmed",
        title=f"Booking confirmed: {facility.name}",
        body=f"Reserved {start_utc.strftime('%Y-%m-%d %H:%M')}–{end_utc.strftime('%H:%M')} UTC.",
        channel="in_app",
        access_token=access_token,
    )
    send_safe_notification(
        repo=repo,
        recipient_id=actor.id,
        event_type="booking_confirmed",
        title=f"Booking confirmation (Email Sink): {facility.name}",
        body=f"Reserved {start_utc.strftime('%Y-%m-%d %H:%M')}–{end_utc.strftime('%H:%M')} UTC.",
        channel="email_sink",
        access_token=access_token,
    )
    return booking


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
    """Cancel a booking (own booking for resident, or any for admin)."""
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
    if existing.status == BookingStatus.CANCELLED:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking is already cancelled.",
            error_code="ALREADY_CANCELLED",
        )
    updated = repo.cancel_booking(booking_id, access_token)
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
        body=f"Your reservation for {existing.start_at.isoformat()} was cancelled.",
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
        body=f"Reminder for your booking starting {existing.start_at.isoformat()}.",
        channel="email_sink",
        access_token=access_token,
    )
    return {"status": "reminder_recorded", "channel": "email_sink", "booking_id": booking_id}
