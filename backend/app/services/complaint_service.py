"""Complaint business rules and authorization checks."""

from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintCreate,
    ComplaintListResponse,
    ComplaintResponse,
    ComplaintStatus,
)


def _resolve_target_apartment(
    actor: CurrentUserResponse,
    requested_apartment_id: str | None,
    repo: DataRepository,
    access_token: str | None,
) -> str:
    """Validate and resolve the apartment ID for a resident complaint."""
    if requested_apartment_id is not None:
        if not repo.is_active_resident_of(actor.id, requested_apartment_id, access_token):
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not an active resident of the selected apartment.",
                error_code="APARTMENT_ACCESS_DENIED",
            )
        return requested_apartment_id

    if len(actor.apartments) == 1:
        return actor.apartments[0].id
    if len(actor.apartments) == 0:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active apartment is linked to your profile.",
            error_code="NO_ACTIVE_APARTMENT",
        )
    raise ApiError(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Multiple apartments are linked to your profile; please select apartment_id.",
        error_code="APARTMENT_REQUIRED",
    )


def submit_complaint(
    actor: CurrentUserResponse,
    payload: ComplaintCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Create a complaint with server-derived resident identity and apartment verification."""
    if actor.role != UserRole.RESIDENT:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only residents can submit resident complaints.",
            error_code="FORBIDDEN_ROLE",
        )

    apartment_id = _resolve_target_apartment(
        actor=actor,
        requested_apartment_id=str(payload.apartment_id) if payload.apartment_id else None,
        repo=repo,
        access_token=access_token,
    )

    return repo.create_complaint(
        resident_id=actor.id,
        apartment_id=apartment_id,
        category=payload.category,
        description=payload.description,
        priority=payload.priority,
        access_token=access_token,
    )


def list_permitted_complaints(
    actor: CurrentUserResponse,
    repo: DataRepository,
    complaint_status: ComplaintStatus | None = None,
    category: ComplaintCategory | None = None,
    limit: int = 20,
    offset: int = 0,
    access_token: str | None = None,
) -> ComplaintListResponse:
    """Return complaints scoped to the authenticated actor's role."""
    if actor.role == UserRole.RESIDENT:
        scoped_resident_id: str | None = actor.id
    elif actor.role == UserRole.ADMIN:
        scoped_resident_id = None
    else:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role does not have permission to view resident complaints.",
            error_code="FORBIDDEN_ROLE",
        )

    items, total = repo.list_complaints(
        resident_id=scoped_resident_id,
        complaint_status=complaint_status,
        category=category,
        limit=limit,
        offset=offset,
        access_token=access_token,
    )
    return ComplaintListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def get_permitted_complaint(
    actor: CurrentUserResponse,
    complaint_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Fetch a single complaint only if the actor is authorized to view it."""
    if actor.role not in (UserRole.RESIDENT, UserRole.ADMIN):
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role does not have permission to view complaints.",
            error_code="FORBIDDEN_ROLE",
        )

    complaint = repo.get_complaint_by_id(complaint_id, access_token)
    if complaint is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
            error_code="COMPLAINT_NOT_FOUND",
        )

    if actor.role == UserRole.RESIDENT and complaint.resident_id != actor.id:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access another resident's complaint.",
            error_code="COMPLAINT_ACCESS_DENIED",
        )

    return complaint
