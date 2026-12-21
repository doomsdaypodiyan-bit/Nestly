"""Community facility catalogue and booking routes."""

from datetime import date
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.facility import (
    BookingCreate,
    BookingDecisionRequest,
    BookingListResponse,
    BookingResponse,
    FacilityAvailabilityResponse,
    FacilityCreate,
    FacilityResponse,
    FacilityUpdate,
    FacilityWeeklyAvailabilityResponse,
)
from app.services import facility_service

router = APIRouter(prefix="/api", tags=["Facilities & Bookings"])


@router.get(
    "/facilities",
    response_model=list[FacilityResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List community facilities",
)
def list_facilities(
    _current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    include_inactive: bool = Query(default=False),
) -> list[FacilityResponse]:
    """Return community facilities (optionally including inactive ones for admin)."""
    return facility_service.list_facilities(
        repo=repo,
        include_inactive=include_inactive,
        access_token=identity.access_token,
    )


@router.post(
    "/facilities",
    response_model=FacilityResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Create a community facility (admin only)",
)
def create_facility(
    payload: FacilityCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> FacilityResponse:
    """Add a new facility with capacity, hours, charges, and rules."""
    return facility_service.create_facility(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.patch(
    "/facilities/{facility_id}",
    response_model=FacilityResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Update facility configuration, hours, rules, or blocked dates (admin only)",
)
def update_facility(
    facility_id: UUID,
    payload: FacilityUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> FacilityResponse:
    """Edit facility availability, charges, restrictions, or active flag."""
    return facility_service.update_facility(
        actor=current_user,
        facility_id=str(facility_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.delete(
    "/facilities/{facility_id}",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Deactivate a community facility (admin only)",
)
def delete_facility(
    facility_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> dict[str, str]:
    """Deactivate a facility so no new reservations are accepted."""
    return facility_service.delete_facility(
        actor=current_user,
        facility_id=str(facility_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/facilities/{facility_id}/availability",
    response_model=FacilityAvailabilityResponse,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Check facility availability for a date",
)
def get_facility_availability(
    facility_id: UUID,
    _current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    target_date: date = Query(default_factory=date.today, alias="date"),
) -> FacilityAvailabilityResponse:
    """Return facility metadata and confirmed bookings for the specified UTC date."""
    return facility_service.get_facility_availability(
        facility_id=str(facility_id),
        target_date=target_date,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/facilities/{facility_id}/weekly-availability",
    response_model=FacilityWeeklyAvailabilityResponse,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Check 7-day facility availability calendar",
)
def get_facility_weekly_availability(
    facility_id: UUID,
    _current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    start_date: date = Query(default_factory=date.today),
) -> FacilityWeeklyAvailabilityResponse:
    """Return 7-day slot counts and blocked-date indicators."""
    return facility_service.get_facility_weekly_availability(
        facility_id=str(facility_id),
        start_date=start_date,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/bookings",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Create a facility booking with backend conflict prevention",
)
def create_booking(
    payload: BookingCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> BookingResponse:
    """Validate facility hours, duration, and overlap before persisting booking."""
    return facility_service.create_booking(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/bookings",
    response_model=BookingListResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List bookings (own for resident, all for admin)",
)
def list_bookings(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> BookingListResponse:
    """Return bookings permitted for the authenticated user."""
    return facility_service.list_bookings(
        actor=current_user,
        repo=repo,
        limit=limit,
        offset=offset,
        access_token=identity.access_token,
    )


@router.delete(
    "/bookings/{booking_id}",
    response_model=BookingResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Cancel a facility booking",
)
def cancel_booking(
    booking_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> BookingResponse:
    """Cancel a booking (own booking for resident, or any for admin)."""
    return facility_service.cancel_booking(
        actor=current_user,
        booking_id=str(booking_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/bookings/{booking_id}/decision",
    response_model=BookingResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Approve or reject a booking requiring admin approval",
)
def decide_booking_approval(
    booking_id: UUID,
    payload: BookingDecisionRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> BookingResponse:
    """Allow community admins to approve or reject pending bookings."""
    return facility_service.decide_booking_approval(
        actor=current_user,
        booking_id=str(booking_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/bookings/{booking_id}/reminder",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Send simulated email-sink reminder for a confirmed booking",
)
def send_booking_reminder(
    booking_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> dict[str, str]:
    """Trigger a safe reminder notification for a confirmed booking."""
    return facility_service.send_booking_reminder(
        actor=current_user,
        booking_id=str(booking_id),
        repo=repo,
        access_token=identity.access_token,
    )
