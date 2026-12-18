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
    ComplaintUpdate,
)
from app.services.common import require_roles, resolve_resident_apartment


def submit_complaint(
    actor: CurrentUserResponse,
    payload: ComplaintCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Create a complaint with server-derived resident identity and apartment verification."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only residents can submit resident complaints.",
    )
    apartment_id = resolve_resident_apartment(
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
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role does not have permission to view resident complaints.",
    )
    scoped_resident_id = actor.id if actor.role == UserRole.RESIDENT else None
    items, total = repo.list_complaints(
        resident_id=scoped_resident_id,
        complaint_status=complaint_status,
        category=category,
        limit=limit,
        offset=offset,
        access_token=access_token,
    )
    return ComplaintListResponse(items=items, total=total, limit=limit, offset=offset)


def get_permitted_complaint(
    actor: CurrentUserResponse,
    complaint_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Fetch a single complaint only if the actor is authorized to view it."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role does not have permission to view complaints.",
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


def update_complaint_admin(
    actor: CurrentUserResponse,
    complaint_id: str,
    payload: ComplaintUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Allow admins to update complaint operational status or priority."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can update complaint operational status.",
    )
    existing = repo.get_complaint_by_id(complaint_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
            error_code="COMPLAINT_NOT_FOUND",
        )
    updated = repo.update_complaint(
        complaint_id=complaint_id,
        complaint_status=payload.status,
        priority=payload.priority,
        access_token=access_token,
    )
    return updated or existing
