"""Business logic for Nestly AI-Powered Grocery Marketplace & Group Purchasing."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import json
import urllib.request
from fastapi import status

from app.core.config import Settings
from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.grocery import GroceryRequestStatus
from app.schemas.grocery_marketplace import (
    AIDemandAnalysisResponse,
    AIDemandRecommendation,
    CampaignStatus,
    CartItemAddRequest,
    CartItemUpdateRequest,
    FulfillmentType,
    GroceryCategoryResponse,
    GroceryOrderCreate,
    GroceryOrderResponse,
    GroceryProductCreate,
    GroceryProductResponse,
    GroceryProductUpdate,
    GroupCampaignCreate,
    GroupCampaignJoinRequest,
    GroupCampaignResponse,
    MarketplaceOrderStatus,
    ShoppingCartResponse,
)
from app.schemas.platform import WorkflowTriggerEvent
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification
from app.services.workflow_service import dispatch_domain_event

DELIVERY_FEE_FLAT = 2.50
FREE_DELIVERY_THRESHOLD = 25.00


def _build_cart_response(items: list) -> ShoppingCartResponse:
    subtotal = round(sum(it.line_total for it in items), 2)
    delivery_charge = (
        DELIVERY_FEE_FLAT if (0 < subtotal < FREE_DELIVERY_THRESHOLD) else 0.0
    )
    return ShoppingCartResponse(
        items=items,
        item_count=len(items),
        subtotal=subtotal,
        delivery_charge=delivery_charge,
        total_price=round(subtotal + delivery_charge, 2),
    )


def _resolve_resident_apartment(
    actor: CurrentUserResponse,
    requested_apt_id: str | None,
    repo: DataRepository,
    access_token: str | None,
) -> str:
    if requested_apt_id:
        if not repo.is_active_resident_of(actor.id, requested_apt_id, access_token):
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not belong to the requested apartment.",
                error_code="APARTMENT_ACCESS_DENIED",
            )
        return requested_apt_id
    if not actor.apartments:
        raise ApiError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active apartment linked to your account for grocery delivery.",
            error_code="APARTMENT_REQUIRED",
        )
    return actor.apartments[0].id


def list_categories(
    repo: DataRepository, access_token: str | None = None
) -> list[GroceryCategoryResponse]:
    return repo.list_grocery_categories(access_token)


def list_products(
    actor: CurrentUserResponse,
    repo: DataRepository,
    category_id: str | None = None,
    search: str | None = None,
    include_inactive: bool = False,
    access_token: str | None = None,
) -> list[GroceryProductResponse]:
    allow_inactive = include_inactive and actor.role == UserRole.ADMIN
    items = repo.list_grocery_products(
        category_id=category_id,
        include_inactive=allow_inactive,
        access_token=access_token,
    )
    if search and search.strip():
        needle = search.strip().lower()
        items = [
            p
            for p in items
            if needle in p.name.lower()
            or needle in (p.description or "").lower()
            or needle in (p.category_name or "").lower()
        ]
    return items


def create_product(
    actor: CurrentUserResponse,
    payload: GroceryProductCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroceryProductResponse:
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can add grocery products.")
    cat = repo.get_grocery_category_by_id(str(payload.category_id), access_token)
    if cat is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grocery category not found.",
            error_code="CATEGORY_NOT_FOUND",
        )
    product = repo.create_grocery_product(payload, access_token)
    repo.record_audit_log(
        actor_id=actor.id,
        action="grocery_product_created",
        entity_type="grocery_product",
        entity_id=product.id,
        metadata={"name": product.name, "price": product.price, "stock": product.stock_quantity},
        access_token=access_token,
    )
    return product


def update_product(
    actor: CurrentUserResponse,
    product_id: str,
    payload: GroceryProductUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroceryProductResponse:
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can update grocery products.")
    updated = repo.update_grocery_product(product_id, payload, access_token)
    if updated is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grocery product not found.",
            error_code="PRODUCT_NOT_FOUND",
        )
    repo.record_audit_log(
        actor_id=actor.id,
        action="grocery_product_updated",
        entity_type="grocery_product",
        entity_id=updated.id,
        metadata={"price": updated.price, "bulk_price": updated.bulk_price, "stock": updated.stock_quantity},
        access_token=access_token,
    )
    return updated


def get_cart(
    actor: CurrentUserResponse, repo: DataRepository, access_token: str | None = None
) -> ShoppingCartResponse:
    require_roles(actor, {UserRole.RESIDENT}, "Only residents have a personal shopping cart.")
    items = repo.list_cart_items(actor.id, access_token)
    return _build_cart_response(items)


def add_to_cart(
    actor: CurrentUserResponse,
    payload: CartItemAddRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> ShoppingCartResponse:
    require_roles(actor, {UserRole.RESIDENT}, "Only residents can add items to their cart.")
    product_id = str(payload.product_id)
    product = repo.get_grocery_product_by_id(product_id, access_token)
    if product is None or not product.active:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grocery product not found or inactive.",
            error_code="PRODUCT_NOT_FOUND",
        )

    existing_items = repo.list_cart_items(actor.id, access_token)
    current_qty = next((it.quantity for it in existing_items if it.product_id == product_id), 0.0)
    new_qty = round(current_qty + payload.quantity, 2)
    if new_qty > product.stock_quantity:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only {product.stock_quantity} {product.unit} of {product.name} in stock.",
            error_code="INSUFFICIENT_STOCK",
        )

    repo.upsert_cart_item(actor.id, product_id, new_qty, access_token)
    return get_cart(actor, repo, access_token)


def update_cart_item(
    actor: CurrentUserResponse,
    product_id: str,
    payload: CartItemUpdateRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> ShoppingCartResponse:
    require_roles(actor, {UserRole.RESIDENT}, "Only residents can update their shopping cart.")
    if payload.quantity <= 0:
        repo.remove_cart_item(actor.id, product_id, access_token)
        return get_cart(actor, repo, access_token)

    product = repo.get_grocery_product_by_id(product_id, access_token)
    if product is None or not product.active:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grocery product not found or inactive.",
            error_code="PRODUCT_NOT_FOUND",
        )
    if payload.quantity > product.stock_quantity:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only {product.stock_quantity} {product.unit} of {product.name} available.",
            error_code="INSUFFICIENT_STOCK",
        )

    repo.upsert_cart_item(actor.id, product_id, round(payload.quantity, 2), access_token)
    return get_cart(actor, repo, access_token)


def remove_cart_item(
    actor: CurrentUserResponse,
    product_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> ShoppingCartResponse:
    require_roles(actor, {UserRole.RESIDENT}, "Only residents can modify their shopping cart.")
    repo.remove_cart_item(actor.id, product_id, access_token)
    return get_cart(actor, repo, access_token)


def checkout_cart(
    actor: CurrentUserResponse,
    payload: GroceryOrderCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroceryOrderResponse:
    require_roles(actor, {UserRole.RESIDENT}, "Only residents can place individual grocery orders.")
    apt_id = _resolve_resident_apartment(
        actor, str(payload.apartment_id) if payload.apartment_id else None, repo, access_token
    )
    cart_items = repo.list_cart_items(actor.id, access_token)
    if not cart_items:
        raise ApiError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your shopping cart is empty.",
            error_code="EMPTY_CART",
        )

    order_lines: list[dict] = []
    subtotal = 0.0
    # Re-validate live prices & stock from DB
    for ci in cart_items:
        prod = repo.get_grocery_product_by_id(ci.product_id, access_token)
        if prod is None or not prod.active:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{ci.product_name} is no longer available.",
                error_code="PRODUCT_UNAVAILABLE",
            )
        if ci.quantity > prod.stock_quantity:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for {prod.name}: {prod.stock_quantity} {prod.unit} remaining.",
                error_code="INSUFFICIENT_STOCK",
            )
        line_total = round(ci.quantity * prod.price, 2)
        subtotal = round(subtotal + line_total, 2)
        order_lines.append(
            {
                "product_id": prod.id,
                "product_name": prod.name,
                "unit": prod.unit,
                "quantity": ci.quantity,
                "unit_price": prod.price,
                "line_total": line_total,
            }
        )

    delivery_charge = (
        DELIVERY_FEE_FLAT
        if (payload.fulfillment_type == FulfillmentType.DELIVERY and 0 < subtotal < FREE_DELIVERY_THRESHOLD)
        else 0.0
    )
    total_price = round(subtotal + delivery_charge, 2)

    for line in order_lines:
        repo.adjust_product_stock(line["product_id"], -line["quantity"], access_token)

    order = repo.create_grocery_order(
        resident_id=actor.id,
        apartment_id=apt_id,
        fulfillment_type=payload.fulfillment_type,
        subtotal=subtotal,
        delivery_charge=delivery_charge,
        total_price=total_price,
        notes=payload.notes,
        items=order_lines,
        access_token=access_token,
    )
    repo.clear_cart(actor.id, access_token)

    send_safe_notification(
        repo=repo,
        recipient_id=actor.id,
        event_type="order_confirmation",
        title=f"Grocery Order {order.order_reference} Placed",
        body=(
            f"Your {order.fulfillment_type.value} order for {len(order.items)} item(s) "
            f"(${order.total_price:.2f}) has been placed."
        ),
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="grocery_order_placed",
        entity_type="grocery_order",
        entity_id=order.id,
        metadata={
            "order_reference": order.order_reference,
            "total_price": order.total_price,
            "fulfillment_type": order.fulfillment_type.value,
        },
        access_token=access_token,
    )
    dispatch_domain_event(
        actor=actor,
        trigger_event=WorkflowTriggerEvent.GROCERY_ORDER_PLACED,
        entity_type="grocery_order",
        entity_id=order.id,
        repo=repo,
        context={"order_reference": order.order_reference, "total_price": order.total_price, "skip_notify": True},
        access_token=access_token,
    )
    return order


def list_orders(
    actor: CurrentUserResponse, repo: DataRepository, access_token: str | None = None
) -> list[GroceryOrderResponse]:
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Only residents and administrators can view grocery orders.",
    )
    resident_filter = actor.id if actor.role == UserRole.RESIDENT else None
    return repo.list_grocery_orders(resident_id=resident_filter, access_token=access_token)


def update_order_status(
    actor: CurrentUserResponse,
    order_id: str,
    new_status: MarketplaceOrderStatus,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroceryOrderResponse:
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Only residents and administrators can update grocery order status.",
    )
    order = repo.get_grocery_order_by_id(order_id, access_token)
    if order is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grocery order not found.",
            error_code="ORDER_NOT_FOUND",
        )

    if actor.role == UserRole.RESIDENT:
        if order.resident_id != actor.id:
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only manage your own grocery orders.",
                error_code="ORDER_ACCESS_DENIED",
            )
        if new_status != MarketplaceOrderStatus.CANCELLED or order.status != MarketplaceOrderStatus.ORDER_PLACED:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail="Residents can only cancel orders while status is Order Placed.",
                error_code="INVALID_ORDER_TRANSITION",
            )
    else:
        if order.status in {MarketplaceOrderStatus.DELIVERED, MarketplaceOrderStatus.CANCELLED}:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot modify order already in '{order.status.value}' status.",
                error_code="INVALID_ORDER_TRANSITION",
            )

    if new_status == MarketplaceOrderStatus.CANCELLED and order.status != MarketplaceOrderStatus.CANCELLED:
        for item in order.items:
            repo.adjust_product_stock(item.product_id, item.quantity, access_token)

    updated = repo.update_grocery_order_status(order_id, new_status, access_token)
    assert updated is not None

    label = new_status.value.replace("_", " ").title()
    event_type = (
        "delivery_notification"
        if new_status in {MarketplaceOrderStatus.READY_FOR_DELIVERY, MarketplaceOrderStatus.DELIVERED}
        else "order_status_update"
    )
    send_safe_notification(
        repo=repo,
        recipient_id=updated.resident_id,
        event_type=event_type,
        title=f"Order {updated.order_reference}: {label}",
        body=f"Your grocery order {updated.order_reference} is now {label}.",
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="grocery_order_status_updated",
        entity_type="grocery_order",
        entity_id=updated.id,
        metadata={"status": new_status.value, "order_reference": updated.order_reference},
        access_token=access_token,
    )
    return updated


def create_campaign(
    actor: CurrentUserResponse,
    payload: GroupCampaignCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupCampaignResponse:
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can create group purchase campaigns.")
    product = repo.get_grocery_product_by_id(str(payload.product_id), access_token)
    if product is None or not product.active:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or inactive.",
            error_code="PRODUCT_NOT_FOUND",
        )
    target = payload.target_quantity or product.min_bulk_quantity
    title = payload.title or f"Community Bulk Buy: {product.name}"
    campaign = repo.create_group_campaign(
        product_id=product.id,
        title=title,
        target_quantity=target,
        unit=product.unit,
        unit_price=product.price,
        bulk_unit_price=product.bulk_price,
        expires_in_hours=payload.expires_in_hours,
        recommended_by_ai=payload.recommended_by_ai,
        ai_rationale=payload.ai_rationale,
        product_name=product.name,
        access_token=access_token,
    )
    for rid in repo.list_resident_ids(access_token):
        send_safe_notification(
            repo=repo,
            recipient_id=rid,
            event_type="group_purchase_opportunity",
            title=f"Group Purchase Open: {product.name}",
            body=(
                f"Save {campaign.savings_percent}% at ${product.bulk_price:.2f}/{product.unit} "
                f"(target: {campaign.target_quantity} {product.unit})."
            ),
            access_token=access_token,
        )
    repo.record_audit_log(
        actor_id=actor.id,
        action="group_campaign_created",
        entity_type="group_campaign",
        entity_id=campaign.id,
        metadata={"campaign_reference": campaign.campaign_reference, "product_id": product.id},
        access_token=access_token,
    )
    return campaign


def list_campaigns(
    repo: DataRepository, access_token: str | None = None
) -> list[GroupCampaignResponse]:
    return repo.list_group_campaigns(access_token)


def join_campaign(
    actor: CurrentUserResponse,
    campaign_id: str,
    payload: GroupCampaignJoinRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupCampaignResponse:
    require_roles(actor, {UserRole.RESIDENT}, "Only residents can join group purchase campaigns.")
    campaign = repo.get_group_campaign_by_id(campaign_id, access_token)
    if campaign is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group purchase campaign not found.",
            error_code="CAMPAIGN_NOT_FOUND",
        )
    if campaign.status not in {CampaignStatus.OPEN, CampaignStatus.TARGET_REACHED}:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Campaign {campaign.campaign_reference} is closed for joining ({campaign.status.value}).",
            error_code="CAMPAIGN_CLOSED",
        )

    prev_status = campaign.status
    estimated_cost = round(payload.quantity * campaign.bulk_unit_price, 2)
    updated = repo.join_group_campaign(
        campaign_id=campaign.id,
        resident_id=actor.id,
        quantity=round(payload.quantity, 2),
        estimated_cost=estimated_cost,
        new_status=campaign.status,
        access_token=access_token,
    )

    if prev_status == CampaignStatus.OPEN and updated.status == CampaignStatus.TARGET_REACHED:
        notified_ids = {p.resident_id for p in updated.participants} | set(repo.list_admin_ids(access_token))
        for uid in notified_ids:
            send_safe_notification(
                repo=repo,
                recipient_id=uid,
                event_type="group_purchase_target_reached",
                title=f"Target Reached: {updated.title}",
                body=(
                    f"{updated.campaign_reference} reached {updated.current_quantity}/{updated.target_quantity} "
                    f"{updated.unit}! Awaiting administrator bulk purchasing approval."
                ),
                access_token=access_token,
            )
        dispatch_domain_event(
            actor=actor,
            trigger_event=WorkflowTriggerEvent.GROUP_PURCHASE_TARGET_REACHED,
            entity_type="group_campaign",
            entity_id=updated.id,
            repo=repo,
            context={
                "campaign_reference": updated.campaign_reference,
                "current_quantity": updated.current_quantity,
                "unit": updated.unit,
                "skip_notify": True,
            },
            access_token=access_token,
        )

    repo.record_audit_log(
        actor_id=actor.id,
        action="group_campaign_joined",
        entity_type="group_campaign",
        entity_id=updated.id,
        metadata={"quantity": payload.quantity, "estimated_cost": estimated_cost},
        access_token=access_token,
    )
    return updated


def approve_campaign(
    actor: CurrentUserResponse,
    campaign_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupCampaignResponse:
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can approve bulk group purchases.",
    )
    campaign = repo.get_group_campaign_by_id(campaign_id, access_token)
    if campaign is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group purchase campaign not found.",
            error_code="CAMPAIGN_NOT_FOUND",
        )
    if campaign.status == CampaignStatus.CANCELLED:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot approve a cancelled group purchase campaign.",
            error_code="CAMPAIGN_CANCELLED",
        )
    if campaign.current_quantity <= 0:
        raise ApiError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot approve a campaign with zero participating quantity.",
            error_code="NO_PARTICIPANTS",
        )

    approved = repo.approve_group_campaign(campaign.id, actor.id, access_token)
    assert approved is not None

    for part in approved.participants:
        send_safe_notification(
            repo=repo,
            recipient_id=part.resident_id,
            event_type="group_purchase_approved",
            title=f"Bulk Purchase Approved: {approved.title}",
            body=(
                f"Administrator approved {approved.campaign_reference} "
                f"({approved.current_quantity} {approved.unit} @ ${approved.bulk_unit_price:.2f})."
            ),
            access_token=access_token,
        )
    repo.record_audit_log(
        actor_id=actor.id,
        action="group_campaign_approved",
        entity_type="group_campaign",
        entity_id=approved.id,
        metadata={"campaign_reference": approved.campaign_reference, "total_qty": approved.current_quantity},
        access_token=access_token,
    )
    return approved


def update_campaign_status(
    actor: CurrentUserResponse,
    campaign_id: str,
    new_status: CampaignStatus,
    repo: DataRepository,
    access_token: str | None = None,
) -> GroupCampaignResponse:
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can update group purchase status.")
    campaign = repo.get_group_campaign_by_id(campaign_id, access_token)
    if campaign is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group purchase campaign not found.",
            error_code="CAMPAIGN_NOT_FOUND",
        )
    if new_status in {CampaignStatus.ORDERED, CampaignStatus.DELIVERED} and campaign.approved_by is None:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrator approval is required before placing or delivering bulk orders.",
            error_code="ADMIN_APPROVAL_REQUIRED",
        )

    updated = repo.update_group_campaign_status(campaign_id, new_status, access_token)
    assert updated is not None
    label = new_status.value.replace("_", " ").title()
    for part in updated.participants:
        send_safe_notification(
            repo=repo,
            recipient_id=part.resident_id,
            event_type="group_purchase_status",
            title=f"Group Buy {updated.campaign_reference}: {label}",
            body=f"{updated.title} status updated to {label}.",
            access_token=access_token,
        )
    return updated


def _try_gemini_demand_summary(
    settings: Settings, recs: list[AIDemandRecommendation]
) -> str | None:
    if not settings.gemini_api_key.strip() or not recs:
        return None
    compact = [
        {
            "product": r.product_name,
            "requested_qty": r.combined_demand_quantity,
            "residents": r.unique_residents,
            "unit": r.unit,
            "regular_price": r.regular_price,
            "bulk_price": r.bulk_price,
            "min_bulk_qty": r.min_bulk_quantity,
            "savings_percent": r.estimated_savings_pct,
        }
        for r in recs[:6]
    ]
    prompt = (
        "You are Nestly's AI Grocery Analyst. Summarize these verified community grocery demand aggregates "
        "in 2 concise sentences explaining which items are strongest candidates for community bulk purchasing. "
        "Do NOT alter or invent any numbers or prices.\n"
        f"Data: {json.dumps(compact)}"
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={settings.gemini_api_key}"
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        text = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
        return text or None
    except Exception:
        return None


def analyze_demand_and_recommend(
    actor: CurrentUserResponse,
    create_recommendations: bool,
    settings: Settings,
    repo: DataRepository,
    access_token: str | None = None,
) -> AIDemandAnalysisResponse:
    """Analyze real DB grocery demand & order history to recommend bulk group purchases.

    Strict rule: uses ONLY deterministic DB prices, stock, and demand quantities.
    Never authorizes payments or approves bulk supplier orders without admin approval.
    """
    if create_recommendations and actor.role != UserRole.ADMIN:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can publish AI-recommended group purchase campaigns.",
            error_code="FORBIDDEN_ROLE",
        )

    raw_requests, _ = repo.list_grocery_requests(
        resident_id=None, limit=200, offset=0, access_token=access_token
    )
    open_requests = [
        r
        for r in raw_requests
        if r.status == GroceryRequestStatus.OPEN
    ]
    all_orders = [
        o
        for o in repo.list_grocery_orders(resident_id=None, access_token=access_token)
        if o.status != MarketplaceOrderStatus.CANCELLED
    ]
    products = repo.list_grocery_products(include_inactive=False, access_token=access_token)
    existing_campaigns = repo.list_group_campaigns(access_token)
    active_campaign_by_prod = {
        c.product_id: c
        for c in existing_campaigns
        if c.status in {CampaignStatus.OPEN, CampaignStatus.TARGET_REACHED}
    }

    demand_by_key: dict[str, dict] = defaultdict(
        lambda: {"req_qty": 0.0, "order_qty": 0.0, "req_count": 0, "residents": set()}
    )
    for req in open_requests:
        k = req.product.strip().lower()
        demand_by_key[k]["req_qty"] += req.quantity
        demand_by_key[k]["req_count"] += 1
        demand_by_key[k]["residents"].add(req.resident_id)

    order_line_count = 0
    for ord_row in all_orders:
        for it in ord_row.items:
            order_line_count += 1
            k = it.product_name.strip().lower()
            demand_by_key[k]["order_qty"] += it.quantity
            demand_by_key[k]["req_count"] += 1
            demand_by_key[k]["residents"].add(ord_row.resident_id)

    recommendations: list[AIDemandRecommendation] = []
    created_campaign_ids: list[str] = []

    for prod in products:
        pname_l = prod.name.strip().lower()
        total_req_qty = 0.0
        total_order_qty = 0.0
        total_req_count = 0
        residents: set[str] = set()
        for key, stats in demand_by_key.items():
            if key == pname_l or key in pname_l or pname_l in key:
                total_req_qty += stats["req_qty"]
                total_order_qty += stats["order_qty"]
                total_req_count += stats["req_count"]
                residents.update(stats["residents"])

        combined_qty = round(total_req_qty + total_order_qty, 2)
        if combined_qty <= 0:
            continue

        # Identify high community demand or multiple independent residents requesting same item
        qualifies = (
            len(residents) >= 2
            or combined_qty >= max(3.0, prod.min_bulk_quantity * 0.4)
        )
        if not qualifies:
            continue

        savings_pct = (
            round(((prod.price - prod.bulk_price) / prod.price) * 100.0, 1)
            if prod.price > 0 and prod.bulk_price <= prod.price
            else 0.0
        )
        rationale = (
            f"{len(residents)} resident(s) combined for {combined_qty} {prod.unit} of {prod.name} "
            f"(target bulk min: {prod.min_bulk_quantity} {prod.unit}). "
            f"Bulk price ${prod.bulk_price:.2f}/{prod.unit} saves {savings_pct}% vs regular ${prod.price:.2f}."
        )
        existing_camp = active_campaign_by_prod.get(prod.id)
        recommendations.append(
            AIDemandRecommendation(
                product_id=prod.id,
                product_name=prod.name,
                unit=prod.unit,
                combined_demand_quantity=combined_qty,
                request_count=total_req_count,
                unique_residents=len(residents),
                min_bulk_quantity=prod.min_bulk_quantity,
                regular_price=prod.price,
                bulk_price=prod.bulk_price,
                estimated_savings_pct=savings_pct,
                meets_bulk_threshold=combined_qty >= prod.min_bulk_quantity,
                existing_campaign_id=existing_camp.id if existing_camp else None,
                rationale=rationale,
            )
        )

    recommendations.sort(
        key=lambda r: (r.unique_residents, r.combined_demand_quantity), reverse=True
    )

    if create_recommendations and actor.role == UserRole.ADMIN:
        resident_ids = repo.list_resident_ids(access_token)
        for rec in recommendations:
            if rec.existing_campaign_id is not None or rec.product_id is None:
                continue
            camp = repo.create_group_campaign(
                product_id=rec.product_id,
                title=f"AI Bulk Recommendation: {rec.product_name}",
                target_quantity=rec.min_bulk_quantity or 10.0,
                unit=rec.unit,
                unit_price=rec.regular_price or 0.0,
                bulk_unit_price=rec.bulk_price or 0.0,
                expires_in_hours=48,
                recommended_by_ai=True,
                ai_rationale=rec.rationale,
                product_name=rec.product_name,
                access_token=access_token,
            )
            created_campaign_ids.append(camp.id)
            rec.existing_campaign_id = camp.id
            for rid in resident_ids:
                send_safe_notification(
                    repo=repo,
                    recipient_id=rid,
                    event_type="group_purchase_opportunity",
                    title=f"AI Group Buy Recommended: {rec.product_name}",
                    body=(
                        f"{rec.unique_residents} neighbors already want {rec.product_name}. "
                        f"Join at ${(rec.bulk_price or 0.0):.2f}/{rec.unit} ({rec.estimated_savings_pct}% off)!"
                    ),
                    access_token=access_token,
                )

    gemini_summary = _try_gemini_demand_summary(settings, recommendations)
    llm_mode = "gemini" if gemini_summary else "deterministic"
    if not gemini_summary:
        if recommendations:
            top = recommendations[0]
            gemini_summary = (
                f"Analyzed {len(open_requests)} open request(s) and {order_line_count} order line(s). "
                f"Identified {len(recommendations)} bulk purchasing candidate(s); top demand is "
                f"{top.product_name} ({top.combined_demand_quantity} {top.unit} across {top.unique_residents} resident(s), "
                f"{top.estimated_savings_pct}% savings). Admin approval remains required before supplier ordering."
            )
        else:
            gemini_summary = (
                f"Analyzed {len(open_requests)} open request(s) and {order_line_count} order line(s). "
                "No products currently meet multi-resident bulk demand thresholds."
            )

    repo.record_audit_log(
        actor_id=actor.id,
        action="ai_grocery_demand_analyzed",
        entity_type="grocery_marketplace",
        entity_id="demand_analysis",
        metadata={
            "recommendation_count": len(recommendations),
            "created_campaigns": len(created_campaign_ids),
            "llm_mode": llm_mode,
        },
        access_token=access_token,
    )

    return AIDemandAnalysisResponse(
        analyzed_at=datetime.now(timezone.utc),
        total_open_requests=len(open_requests),
        total_historical_order_lines=order_line_count,
        llm_mode=llm_mode,
        summary=gemini_summary,
        recommendations=recommendations,
        created_campaign_ids=created_campaign_ids,
    )
