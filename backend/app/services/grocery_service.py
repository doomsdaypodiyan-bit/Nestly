"""Grocery demand intake, unit normalization, vendor comparison, and group order rules."""

import hashlib
from datetime import date, datetime, timedelta, timezone
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.grocery import (
    AggregatedDemandItem,
    DemandAggregationResponse,
    GroceryListResponse,
    GroceryRequestCreate,
    GroceryRequestResponse,
    GroceryRequestStatus,
    GroupOrderApprovalRequest,
    GroupOrderPriceUpdate,
    GroupOrderProposeRequest,
    GroupOrderResponse,
    GroupOrderStatusUpdate,
    VendorComparisonOption,
    VendorQuoteResponse,
    VendorResponse,
)
from app.services.common import require_roles, resolve_resident_apartment
from app.services.notification_service import send_safe_notification

UNIT_CONVERSIONS: dict[str, tuple[str, float]] = {
    "g": ("kg", 0.001),
    "gram": ("kg", 0.001),
    "grams": ("kg", 0.001),
    "kg": ("kg", 1.0),
    "ml": ("liter", 0.001),
    "l": ("liter", 1.0),
    "liter": ("liter", 1.0),
    "liters": ("liter", 1.0),
    "pack": ("pack", 1.0),
    "packs": ("pack", 1.0),
    "dozen": ("dozen", 1.0),
    "pcs": ("pcs", 1.0),
    "piece": ("pcs", 1.0),
}


def normalize_unit_and_qty(unit: str, quantity: float) -> tuple[str, float]:
    """Normalize weight/volume units to base units (kg, liter) when compatible."""
    key = unit.strip().lower()
    if key in UNIT_CONVERSIONS:
        base_unit, factor = UNIT_CONVERSIONS[key]
        return base_unit, round(quantity * factor, 3)
    return key, round(quantity, 3)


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


def aggregate_grocery_demand(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> DemandAggregationResponse:
    """Normalize units and aggregate open/aggregated grocery demand across residents."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot aggregate grocery demand.",
    )
    all_requests, _ = repo.list_grocery_requests(
        resident_id=None, limit=100, offset=0, access_token=access_token
    )
    active = [
        r
        for r in all_requests
        if r.status in (GroceryRequestStatus.OPEN, GroceryRequestStatus.AGGREGATED)
    ]

    buckets: dict[tuple[str, str, date], dict] = {}
    units_seen: dict[tuple[str, date], set[str]] = {}

    for req in active:
        norm_product = " ".join(req.product.strip().lower().split())
        norm_unit, norm_qty = normalize_unit_and_qty(req.unit, req.quantity)
        units_seen.setdefault((norm_product, req.requested_for), set()).add(norm_unit)

        key = (norm_product, norm_unit, req.requested_for)
        if key not in buckets:
            buckets[key] = {
                "product": req.product.strip().title(),
                "normalized_unit": norm_unit,
                "total_quantity": 0.0,
                "requested_for": req.requested_for,
                "request_count": 0,
                "resident_ids": [],
                "request_ids": [],
            }
        b = buckets[key]
        b["total_quantity"] = round(b["total_quantity"] + norm_qty, 3)
        b["request_count"] += 1
        if req.resident_id not in b["resident_ids"]:
            b["resident_ids"].append(req.resident_id)
        b["request_ids"].append(req.id)

    mismatches = [
        f"Unit mismatch for '{prod}' on {dt.isoformat()}: {', '.join(sorted(u_set))}"
        for (prod, dt), u_set in units_seen.items()
        if len(u_set) > 1
    ]

    items = [AggregatedDemandItem(**b) for b in buckets.values()]
    return DemandAggregationResponse(items=items, unit_mismatches=mismatches)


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


def compare_vendors_for_product(
    actor: CurrentUserResponse,
    product: str | None,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[VendorComparisonOption]:
    """Compare available vendor quotes for a product, preserving real/demo labels."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role cannot compare vendor prices.",
    )
    vendors = {v.id: v for v in repo.list_vendors(access_token)}
    quotes = repo.list_all_vendor_quotes(product_query=product, access_token=access_token)
    options: list[VendorComparisonOption] = []
    for q in quotes:
        vendor = vendors.get(q.vendor_id)
        if not vendor:
            continue
        options.append(
            VendorComparisonOption(
                vendor_id=vendor.id,
                vendor_name=vendor.name,
                location_area=vendor.location_area,
                product=q.product,
                unit=q.unit,
                unit_price=q.price,
                available=q.availability,
                quote_time=q.quote_time,
                source_type=q.source_type,
            )
        )
    options.sort(key=lambda o: (not o.available, o.unit_price))
    return options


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


def propose_group_order(
    actor: CurrentUserResponse,
    payload: GroupOrderProposeRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupOrderResponse:
    """Create a group order proposal from aggregated resident demand and a vendor quote."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can publish group procurement proposals.",
    )
    vendor_id = str(payload.vendor_id)
    vendors = {v.id: v for v in repo.list_vendors(access_token)}
    if vendor_id not in vendors:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active vendor not found.",
            error_code="VENDOR_NOT_FOUND",
        )

    quotes = repo.list_vendor_quotes(vendor_id, access_token)
    matching_quote = next(
        (
            q
            for q in quotes
            if q.product.strip().lower() == payload.product.strip().lower() and q.availability
        ),
        None,
    )
    if matching_quote is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor has no available quote for '{payload.product}'.",
            error_code="VENDOR_QUOTE_UNAVAILABLE",
        )

    all_requests, _ = repo.list_grocery_requests(
        resident_id=None, limit=100, offset=0, access_token=access_token
    )
    target_norm = payload.product.strip().lower()
    matching_reqs = [
        r
        for r in all_requests
        if r.product.strip().lower() == target_norm
        and r.status in (GroceryRequestStatus.OPEN, GroceryRequestStatus.AGGREGATED)
        and (payload.requested_for is None or r.requested_for == payload.requested_for)
    ]
    if not matching_reqs:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No open grocery requests found for '{payload.product}'.",
            error_code="NO_OPEN_DEMAND",
        )

    quote_unit, _ = normalize_unit_and_qty(matching_quote.unit, 1.0)
    per_resident: dict[str, float] = {}
    request_ids: list[str] = []
    for req in matching_reqs:
        norm_unit, norm_qty = normalize_unit_and_qty(req.unit, req.quantity)
        if norm_unit != quote_unit:
            raise ApiError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Unit mismatch: request unit '{req.unit}' cannot be combined with "
                    f"vendor quote unit '{matching_quote.unit}'."
                ),
                error_code="UNIT_MISMATCH",
            )
        per_resident[req.resident_id] = round(
            per_resident.get(req.resident_id, 0.0) + norm_qty, 3
        )
        request_ids.append(req.id)

    total_qty = round(sum(per_resident.values()), 3)
    shares = [
        {
            "resident_id": rid,
            "quantity_share": f"{qty} {quote_unit} {matching_quote.product}",
            "amount_share": round(qty * matching_quote.price, 2),
        }
        for rid, qty in per_resident.items()
    ]
    snapshot_raw = f"{vendor_id}:{matching_quote.product}:{total_qty}:{matching_quote.price}"
    snapshot_hash = hashlib.sha256(snapshot_raw.encode("utf-8")).hexdigest()[:16]
    expires_at = datetime.now(timezone.utc) + timedelta(hours=payload.expires_in_hours)

    order = repo.create_group_order_proposal(
        vendor_id=vendor_id,
        product=matching_quote.product,
        total_quantity=total_qty,
        unit=quote_unit,
        unit_price=matching_quote.price,
        source_type=matching_quote.source_type,
        expires_at=expires_at,
        shares=shares,
        price_snapshot_hash=snapshot_hash,
        request_ids=request_ids,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="group_order_proposed",
        entity_type="group_order",
        entity_id=order.id,
        metadata={"product": matching_quote.product, "source_type": matching_quote.source_type},
        access_token=access_token,
    )
    for rid in per_resident:
        send_safe_notification(
            repo=repo,
            recipient_id=rid,
            event_type="group_order_approval_requested",
            title=f"Group order proposal: {matching_quote.product}",
            body=(
                f"Review & approve your share from {vendors[vendor_id].name} "
                f"({matching_quote.source_type.upper()} quote)."
            ),
            access_token=access_token,
        )
    return order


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
    updated = repo.record_group_order_decision(
        order_id=order_id,
        resident_id=actor.id,
        decision=payload.decision,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action=f"group_order_{payload.decision.value}",
        entity_type="group_order",
        entity_id=order_id,
        metadata={"decision": payload.decision.value},
        access_token=access_token,
    )
    return updated


def advance_group_order_status(
    actor: CurrentUserResponse,
    order_id: str,
    payload: GroupOrderStatusUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupOrderResponse:
    """Advance order fulfillment status ONLY when all required approvals are captured."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can update group order fulfillment status.",
    )
    order = repo.get_group_order_by_id(order_id, access_token)
    if order is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group order not found.",
            error_code="GROUP_ORDER_NOT_FOUND",
        )
    if payload.order_status != "cancelled" and order.approval_status != "approved":
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot place or fulfill an order without full participant approval.",
            error_code="ORDER_NOT_APPROVED",
        )
    updated = repo.update_group_order_status(order_id, payload.order_status, access_token)
    repo.record_audit_log(
        actor_id=actor.id,
        action="group_order_status_updated",
        entity_type="group_order",
        entity_id=order_id,
        metadata={"order_status": payload.order_status},
        access_token=access_token,
    )
    for part in order.participants:
        send_safe_notification(
            repo=repo,
            recipient_id=part.resident_id,
            event_type="group_order_status",
            title=f"Group order {payload.order_status}",
            body=f"Order from {order.vendor_name or 'vendor'} ({order.source_type}) is now {payload.order_status}.",
            access_token=access_token,
        )
    return updated or order


def adjust_group_order_price(
    actor: CurrentUserResponse,
    order_id: str,
    payload: GroupOrderPriceUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupOrderResponse:
    """Adjust total estimate and invalidate stale approvals so participants must re-approve."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can adjust group order quotes.",
    )
    order = repo.get_group_order_by_id(order_id, access_token)
    if order is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group order not found.",
            error_code="GROUP_ORDER_NOT_FOUND",
        )
    new_hash = hashlib.sha256(f"{order_id}:{payload.total_estimate}".encode("utf-8")).hexdigest()[:16]
    updated = repo.update_group_order_price_invalidate_approvals(
        order_id=order_id,
        new_total_estimate=payload.total_estimate,
        price_snapshot_hash=new_hash,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="group_order_price_adjusted_approvals_reset",
        entity_type="group_order",
        entity_id=order_id,
        metadata={"new_total_estimate": payload.total_estimate},
        access_token=access_token,
    )
    for part in order.participants:
        send_safe_notification(
            repo=repo,
            recipient_id=part.resident_id,
            event_type="group_order_reapproval_required",
            title="Group order price updated — re-approval required",
            body=f"Estimate changed to ${payload.total_estimate:.2f}. Previous approvals were invalidated.",
            access_token=access_token,
        )
    return updated or order
