"""Maintenance technician and work-order business rules."""

from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.complaint import (
    TechnicianResponse,
    WorkOrderCreate,
    WorkOrderListResponse,
    WorkOrderResponse,
    WorkOrderStatus,
    WorkOrderStatusUpdate,
)
from app.services.common import require_roles

ALLOWED_TRANSITIONS: dict[WorkOrderStatus, set[WorkOrderStatus]] = {
    WorkOrderStatus.ASSIGNED: {WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.CANCELLED},
    WorkOrderStatus.IN_PROGRESS: {WorkOrderStatus.RESOLVED, WorkOrderStatus.CANCELLED},
    WorkOrderStatus.RESOLVED: {WorkOrderStatus.CLOSED},
    WorkOrderStatus.CLOSED: set(),
    WorkOrderStatus.CANCELLED: set(),
}


def list_technicians(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[TechnicianResponse]:
    """List active technicians for admin dispatch or technician lookup."""
    require_roles(
        actor,
        {UserRole.ADMIN, UserRole.TECHNICIAN},
        "Only admins and technicians can view the technician roster.",
    )
    return repo.list_technicians(access_token)


def assign_work_order(
    actor: CurrentUserResponse,
    payload: WorkOrderCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> WorkOrderResponse:
    """Assign an active technician to a complaint (admin only)."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can assign technicians to complaints.",
    )
    complaint = repo.get_complaint_by_id(str(payload.complaint_id), access_token)
    if complaint is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
            error_code="COMPLAINT_NOT_FOUND",
        )
    tech = repo.get_technician_by_id(str(payload.technician_id), access_token)
    if tech is None or not tech.active:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active technician not found.",
            error_code="TECHNICIAN_NOT_FOUND",
        )
    return repo.create_work_order(
        complaint_id=str(payload.complaint_id),
        technician_id=str(payload.technician_id),
        assigned_by=actor.id,
        access_token=access_token,
    )


def list_work_orders(
    actor: CurrentUserResponse,
    repo: DataRepository,
    work_status: WorkOrderStatus | None = None,
    limit: int = 20,
    offset: int = 0,
    access_token: str | None = None,
) -> WorkOrderListResponse:
    """List all work orders for admin or assigned work orders for technician."""
    require_roles(
        actor,
        {UserRole.ADMIN, UserRole.TECHNICIAN},
        "Only admins and technicians can view work orders.",
    )
    scoped_tech_id: str | None = None
    if actor.role == UserRole.TECHNICIAN:
        tech = repo.get_technician_by_profile_id(actor.id, access_token)
        if tech is None:
            return WorkOrderListResponse(items=[], total=0, limit=limit, offset=offset)
        scoped_tech_id = tech.id

    items, total = repo.list_work_orders(
        technician_id=scoped_tech_id,
        work_status=work_status,
        limit=limit,
        offset=offset,
        access_token=access_token,
    )
    return WorkOrderListResponse(items=items, total=total, limit=limit, offset=offset)


def update_work_order_status(
    actor: CurrentUserResponse,
    work_order_id: str,
    payload: WorkOrderStatusUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> WorkOrderResponse:
    """Update work order progress after validating role ownership and state transition."""
    require_roles(
        actor,
        {UserRole.ADMIN, UserRole.TECHNICIAN},
        "Only admins and assigned technicians can update work orders.",
    )
    existing = repo.get_work_order_by_id(work_order_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Work order not found.",
            error_code="WORK_ORDER_NOT_FOUND",
        )

    if actor.role == UserRole.TECHNICIAN:
        tech = repo.get_technician_by_profile_id(actor.id, access_token)
        if tech is None or existing.technician_id != tech.id:
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update work orders assigned to you.",
                error_code="WORK_ORDER_ACCESS_DENIED",
            )

    allowed_next = ALLOWED_TRANSITIONS.get(existing.status, set())
    if payload.status not in allowed_next:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition work order from '{existing.status.value}' to '{payload.status.value}'.",
            error_code="INVALID_STATE_TRANSITION",
        )

    updated = repo.update_work_order_status(
        work_order_id=work_order_id,
        new_status=payload.status,
        resolution_note=payload.resolution_note,
        access_token=access_token,
    )
    return updated or existing
