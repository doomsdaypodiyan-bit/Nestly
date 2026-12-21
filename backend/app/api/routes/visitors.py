"""Visitor registration, resident approval, and security gate routes."""

from datetime import date
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.visitor import (
    VisitorApprovalRequest,
    VisitorCategory,
    VisitorCreate,
    VisitorEntryLogResponse,
    VisitorListResponse,
    VisitorResponse,
    VisitorStatus,
)
from app.services import visitor_service

router = APIRouter(prefix="/api/visitors", tags=["Visitors & Security"])


@router.post(
    "",
    response_model=VisitorResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Register an expected visitor",
)
def register_visitor(
    payload: VisitorCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> VisitorResponse:
    """Register a visitor request in pending state."""
    return visitor_service.register_visitor(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "",
    response_model=VisitorListResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List visitors permitted for the authenticated role",
)
def list_visitors(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    visitor_status: VisitorStatus | None = Query(default=None, alias="status"),
    category: VisitorCategory | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    target_date: date | None = Query(default=None, alias="date"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> VisitorListResponse:
    """Residents see only their own apartment's visitors; security/admin see all."""
    return visitor_service.list_visitors(
        actor=current_user,
        repo=repo,
        visitor_status=visitor_status,
        visitor_category=category,
        search_query=q,
        target_date=target_date,
        limit=limit,
        offset=offset,
        access_token=identity.access_token,
    )


@router.get(
    "/logs",
    response_model=list[VisitorEntryLogResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List recent gate entry/exit logs (security and admin only)",
)
def list_gate_logs(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    limit: int = Query(default=30, ge=1, le=100),
) -> list[VisitorEntryLogResponse]:
    """Return recent security gate entry and exit events."""
    return visitor_service.list_gate_logs(
        actor=current_user,
        repo=repo,
        limit=limit,
        access_token=identity.access_token,
    )


@router.post(
    "/{visitor_id}/approval",
    response_model=VisitorResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Host resident approval or rejection of visitor request",
)
def approve_or_reject_visitor(
    visitor_id: UUID,
    payload: VisitorApprovalRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> VisitorResponse:
    """Record an authenticated host resident's approval or rejection."""
    return visitor_service.decide_visitor_approval(
        actor=current_user,
        visitor_id=str(visitor_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/{visitor_id}/entry",
    response_model=VisitorEntryLogResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Log visitor gate entry (security only; requires resident approval)",
)
def log_visitor_entry(
    visitor_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> VisitorEntryLogResponse:
    """Check approval and expiry in backend before recording gate entry."""
    return visitor_service.record_visitor_entry(
        actor=current_user,
        visitor_id=str(visitor_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/{visitor_id}/exit",
    response_model=VisitorEntryLogResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Log visitor gate exit (security only)",
)
def log_visitor_exit(
    visitor_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> VisitorEntryLogResponse:
    """Record gate exit for a checked-in visitor."""
    return visitor_service.record_visitor_exit(
        actor=current_user,
        visitor_id=str(visitor_id),
        repo=repo,
        access_token=identity.access_token,
    )
