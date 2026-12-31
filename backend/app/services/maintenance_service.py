"""Maintenance technician and work-order business rules."""

from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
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
from app.schemas.platform import WorkflowTriggerEvent
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification
from app.services.workflow_service import dispatch_domain_event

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
        {UserRole.ADMIN, UserRole.MAINTENANCE},
        "Only admins and maintenance staff can view the technician roster.",
    )
    return repo.list_technicians(access_token)


def get_eligible_technicians(
    actor: CurrentUserResponse,
    category: ComplaintCategory | None,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[EligibleTechnicianResponse]:
    """Rank available technicians by skill match and lowest active workload."""
    require_roles(
        actor,
        {UserRole.ADMIN, UserRole.MAINTENANCE},
        "Only admins and maintenance staff can query eligible technicians.",
    )
    techs = repo.list_technicians(access_token)
    all_orders, _ = repo.list_work_orders(
        technician_id=None, work_status=None, limit=100, offset=0, access_token=access_token
    )
    active_counts: dict[str, int] = {}
    for wo in all_orders:
        if wo.status in (WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS):
            active_counts[wo.technician_id] = active_counts.get(wo.technician_id, 0) + 1

    eligible: list[EligibleTechnicianResponse] = []
    for tech in techs:
        if not tech.active or tech.availability_status != "available":
            continue
        skill_match = bool(category and category.value in [s.lower() for s in tech.skills])
        eligible.append(
            EligibleTechnicianResponse(
                technician=tech,
                skill_match=skill_match,
                active_workload=active_counts.get(tech.id, 0),
            )
        )
    eligible.sort(key=lambda item: (not item.skill_match, item.active_workload))
    return eligible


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
    wo = repo.create_work_order(
        complaint_id=str(payload.complaint_id),
        technician_id=str(payload.technician_id),
        assigned_by=actor.id,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="work_order_assigned",
        entity_type="work_order",
        entity_id=wo.id,
        metadata={"complaint_id": wo.complaint_id, "technician_id": wo.technician_id},
        access_token=access_token,
    )
    send_safe_notification(
        repo=repo,
        recipient_id=complaint.resident_id,
        event_type="work_order_assigned",
        title="Technician assigned to your complaint",
        body=f"{tech.display_name} has been assigned to your {complaint.category.value} complaint.",
        access_token=access_token,
    )
    send_safe_notification(
        repo=repo,
        recipient_id=tech.profile_id,
        event_type="work_order_assigned",
        title="New maintenance work order assigned",
        body=f"Assigned {complaint.category.value} issue at {complaint.apartment_label or 'unit'}.",
        access_token=access_token,
    )
    dispatch_domain_event(
        actor=actor,
        trigger_event=WorkflowTriggerEvent.TICKET_ASSIGNED,
        entity_type="work_order",
        entity_id=wo.id,
        repo=repo,
        context={"complaint_id": wo.complaint_id, "technician_name": tech.display_name, "skip_notify": True},
        access_token=access_token,
    )
    return wo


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
        {UserRole.ADMIN, UserRole.MAINTENANCE},
        "Only admins and maintenance staff can view work orders.",
    )
    scoped_tech_id: str | None = None
    if actor.role == UserRole.MAINTENANCE:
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
        {UserRole.ADMIN, UserRole.MAINTENANCE},
        "Only admins and assigned maintenance staff can update work orders.",
    )
    existing = repo.get_work_order_by_id(work_order_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Work order not found.",
            error_code="WORK_ORDER_NOT_FOUND",
        )

    if actor.role == UserRole.MAINTENANCE:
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
    repo.record_audit_log(
        actor_id=actor.id,
        action="work_order_status_updated",
        entity_type="work_order",
        entity_id=work_order_id,
        metadata={"status": payload.status.value},
        access_token=access_token,
    )
    if payload.status == WorkOrderStatus.RESOLVED:
        complaint = repo.get_complaint_by_id(existing.complaint_id, access_token)
        if complaint:
            send_safe_notification(
                repo=repo,
                recipient_id=complaint.resident_id,
                event_type="work_order_resolved",
                title="Complaint resolved — please confirm",
                body=f"Your {complaint.category.value} work order is marked resolved. Please confirm closure.",
                access_token=access_token,
            )
        dispatch_domain_event(
            actor=actor,
            trigger_event=WorkflowTriggerEvent.TICKET_COMPLETED,
            entity_type="work_order",
            entity_id=work_order_id,
            repo=repo,
            context={"complaint_id": existing.complaint_id, "skip_notify": True},
            access_token=access_token,
        )
    return updated or existing
