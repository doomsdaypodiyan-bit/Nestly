"""Grocery demand intake, vendor directory, and group order approval rules."""

from datetime import datetime, timezone
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.grocery import (
    GroceryListResponse,
    GroceryRequestCreate,
    GroceryRequestResponse,
    GroupOrderApprovalRequest,
    GroupOrderResponse,
    VendorQuoteResponse,
    VendorResponse,
)
from app.services.common import require_roles, resolve_resident_apartment


def submit_grocery_request(
    actor: CurrentUserResponse,
    payload: GroceryRequestCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroceryRequestResponse:
    """Record a resident's grocery item request."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only residents can submit grocery requests.",
    )
    apartment_id = resolve_resident_apartment(
        actor=actor,
        requested_apartment_id=str(payload.apartment_id) if payload.apartment_id else None,
        repo=repo,
        access_token=access_token,
    )
    return repo.create_grocery_request(
        resident_id=actor.id,
        apartment_id=apartment_id,
        product=payload.product,
        quantity=payload.quantity,
        unit=payload.unit,
        requested_for=payload.requested_for,
        access_token=access_token,
    )


def list_grocery_requests(
    actor: CurrentUserResponse,
    repo: DataRepository,
    limit: int = 20,
    offset: int = 0,
    access_token: str | None = None,
) -> GroceryListResponse:
    """List own grocery requests for residents or all requests for admin."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot view grocery requests.",
    )
    scoped_resident = actor.id if actor.role == UserRole.RESIDENT else None
    items, total = repo.list_grocery_requests(
        resident_id=scoped_resident,
        limit=limit,
        offset=offset,
        access_token=access_token,
    )
    return GroceryListResponse(items=items, total=total, limit=limit, offset=offset)


def list_vendors(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[VendorResponse]:
    """List active vendors for residents and admins."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot access procurement vendors.",
    )
    return repo.list_vendors(access_token)


def list_vendor_quotes(
    actor: CurrentUserResponse,
    vendor_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[VendorQuoteResponse]:
    """List timestamped vendor quotes labeled real or demo."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot access vendor quotes.",
    )
    return repo.list_vendor_quotes(vendor_id, access_token)


def list_group_orders(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[GroupOrderResponse]:
    """List group orders where the resident participates, or all orders for admin."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot access group procurement orders.",
    )
    scoped_resident = actor.id if actor.role == UserRole.RESIDENT else None
    return repo.list_group_orders(resident_id=scoped_resident, access_token=access_token)


def decide_group_order_approval(
    actor: CurrentUserResponse,
    order_id: str,
    payload: GroupOrderApprovalRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupOrderResponse:
    """Record explicit resident approval or rejection for their group order share."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only participating residents can approve or reject their group order share.",
    )
    order = repo.get_group_order_by_id(order_id, access_token)
    if order is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group order proposal not found.",
            error_code="GROUP_ORDER_NOT_FOUND",
        )
    if not any(p.resident_id == actor.id for p in order.participants):
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a participant in this group order.",
            error_code="GROUP_ORDER_ACCESS_DENIED",
        )
    expires_at = (
        order.expires_at
        if order.expires_at.tzinfo is not None
        else order.expires_at.replace(tzinfo=timezone.utc)
    )
    if expires_at <= datetime.now(timezone.utc):
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="This group order proposal has expired.",
            error_code="GROUP_ORDER_EXPIRED",
        )
    return repo.record_group_order_decision(
        order_id=order_id,
        resident_id=actor.id,
        decision=payload.decision,
        access_token=access_token,
    )
