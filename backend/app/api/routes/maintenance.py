"""Maintenance technician directory and work-order routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.complaint import (
    ComplaintCategory,
    EligibleTechnicianResponse,
    TechnicianResponse,
    WorkOrderCreate,
    WorkOrderListResponse,
    WorkOrderResponse,
    WorkOrderStatus,
    WorkOrderStatusUpdate,
)
from app.services import maintenance_service

router = APIRouter(prefix="/api", tags=["Maintenance"])


@router.get(
    "/technicians",
    response_model=list[TechnicianResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List active technicians",
)
def list_technicians(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[TechnicianResponse]:
    """Return active technicians for admin dispatch or technician view."""
    return maintenance_service.list_technicians(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.get(
    "/technicians/eligible",
    response_model=list[EligibleTechnicianResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List eligible available technicians ranked by skill and workload",
)
def list_eligible_technicians(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    category: ComplaintCategory | None = Query(default=None),
) -> list[EligibleTechnicianResponse]:
    """Return available technicians sorted by skill match and fewest active orders."""
    return maintenance_service.get_eligible_technicians(
        actor=current_user,
        category=category,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/work-orders",
    response_model=WorkOrderResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Assign a technician to a complaint (admin only)",
)
def create_work_order(
    payload: WorkOrderCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> WorkOrderResponse:
    """Create a work order and move complaint status to assigned."""
    return maintenance_service.assign_work_order(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/work-orders",
    response_model=WorkOrderListResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List work orders (all for admin, assigned-only for technician)",
)
def list_work_orders(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    work_status: WorkOrderStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> WorkOrderListResponse:
    """List work orders permitted for the authenticated user."""
    return maintenance_service.list_work_orders(
        actor=current_user,
        repo=repo,
        work_status=work_status,
        limit=limit,
        offset=offset,
        access_token=identity.access_token,
    )


@router.patch(
    "/work-orders/{work_order_id}/status",
    response_model=WorkOrderResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Update work order status",
)
def update_work_order_status(
    work_order_id: UUID,
    payload: WorkOrderStatusUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> WorkOrderResponse:
    """Progress a work order through valid lifecycle states."""
    return maintenance_service.update_work_order_status(
        actor=current_user,
        work_order_id=str(work_order_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )
