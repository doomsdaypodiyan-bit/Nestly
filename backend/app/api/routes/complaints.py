"""Complaint submission and retrieval routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintClassificationResponse,
    ComplaintCreate,
    ComplaintListResponse,
    ComplaintResponse,
    ComplaintStatus,
    ComplaintUpdate,
    ConfirmResolutionRequest,
)
from app.services import complaint_service

router = APIRouter(prefix="/api/complaints", tags=["Complaints"])


@router.post(
    "",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Submit a resident complaint",
)
def create_complaint(
    payload: ComplaintCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ComplaintResponse:
    """Create a complaint with server-derived resident identity."""
    return complaint_service.submit_complaint(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "",
    response_model=ComplaintListResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List complaints permitted for the authenticated user",
)
def list_complaints(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    complaint_status: ComplaintStatus | None = Query(default=None, alias="status"),
    category: ComplaintCategory | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ComplaintListResponse:
    """List complaints belonging to the resident (or all complaints for admin)."""
    return complaint_service.list_permitted_complaints(
        actor=current_user,
        repo=repo,
        complaint_status=complaint_status,
        category=category,
        limit=limit,
        offset=offset,
        access_token=identity.access_token,
    )


@router.get(
    "/{complaint_id}",
    response_model=ComplaintResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Get a single complaint by ID",
)
def get_complaint(
    complaint_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ComplaintResponse:
    """Return a single complaint if the authenticated user is permitted to view it."""
    return complaint_service.get_permitted_complaint(
        actor=current_user,
        complaint_id=str(complaint_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.patch(
    "/{complaint_id}",
    response_model=ComplaintResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Admin update of complaint status or priority",
)
def update_complaint(
    complaint_id: UUID,
    payload: ComplaintUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ComplaintResponse:
    """Allow admins to update complaint operational status or priority."""
    return complaint_service.update_complaint_admin(
        actor=current_user,
        complaint_id=str(complaint_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/{complaint_id}/classify",
    response_model=ComplaintClassificationResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Generate advisory AI classification & urgency suggestion",
)
def classify_complaint(
    complaint_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ComplaintClassificationResponse:
    """Suggest category & priority without modifying operational complaint status."""
    return complaint_service.classify_complaint_advisory(
        actor=current_user,
        complaint_id=str(complaint_id),
        settings=settings,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/{complaint_id}/confirm-resolution",
    response_model=ComplaintResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Confirm complaint resolution and close ticket",
)
def confirm_complaint_resolution(
    complaint_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    payload: ConfirmResolutionRequest | None = None,
) -> ComplaintResponse:
    """Allow owning resident or admin to confirm resolution on a resolved complaint."""
    note = payload.note if payload else None
    return complaint_service.confirm_complaint_resolution(
        actor=current_user,
        complaint_id=str(complaint_id),
        note=note,
        repo=repo,
        access_token=identity.access_token,
    )
