"""Resident dashboard summary, family members, activity history, and community info rules."""

from datetime import datetime, timezone
from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.complaint import ComplaintStatus
from app.schemas.facility import BookingStatus
from app.schemas.grocery import GroceryRequestStatus
from app.schemas.grocery_marketplace import MarketplaceOrderStatus
from app.schemas.resident import (
    CommunityContactCreate,
    CommunityContactResponse,
    CommunityEventCreate,
    CommunityEventResponse,
    CommunityInfoResponse,
    CommunityNoticeCreate,
    CommunityNoticeResponse,
    FamilyMemberCreate,
    FamilyMemberResponse,
    ResidentActivityItem,
    ResidentDashboardSummary,
    StatusBreakdownItem,
)
from app.services.common import require_roles, resolve_resident_apartment


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def list_family_members(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[FamilyMemberResponse]:
    """Return family members belonging only to the authenticated resident."""
    return repo.list_family_members(actor.id, access_token)


def add_family_member(
    actor: CurrentUserResponse,
    payload: FamilyMemberCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> FamilyMemberResponse:
    """Add a family member to the authenticated user's household."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only residents can manage household family members.",
    )
    apt_id: str | None = None
    if payload.apartment_id or actor.apartments:
        apt_id = resolve_resident_apartment(
            actor=actor,
            requested_apartment_id=str(payload.apartment_id) if payload.apartment_id else None,
            repo=repo,
            access_token=access_token,
        )
    return repo.create_family_member(
        resident_id=actor.id,
        apartment_id=apt_id,
        full_name=payload.full_name,
        relationship=payload.relationship,
        age=payload.age,
        phone=payload.phone.strip() if payload.phone else None,
        access_token=access_token,
    )


def remove_family_member(
    actor: CurrentUserResponse,
    member_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> dict[str, str]:
    """Delete one family member owned by the authenticated resident."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only residents can remove household family members.",
    )
    deleted = repo.delete_family_member(member_id, actor.id, access_token)
    if not deleted:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Family member not found in your household.",
            error_code="FAMILY_MEMBER_NOT_FOUND",
        )
    return {"status": "deleted", "id": member_id}


def get_community_info(
    repo: DataRepository,
    access_token: str | None = None,
) -> CommunityInfoResponse:
    """Fetch community notices, upcoming events, and important contacts from DB."""
    return CommunityInfoResponse(
        notices=repo.list_community_notices(access_token),
        events=repo.list_community_events(access_token),
        contacts=repo.list_community_contacts(access_token),
    )


def create_notice(
    actor: CurrentUserResponse,
    payload: CommunityNoticeCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> CommunityNoticeResponse:
    """Publish a community notice (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can publish community notices.")
    return repo.create_community_notice(
        title=payload.title.strip(),
        content=payload.content.strip(),
        category=payload.category,
        pinned=payload.pinned,
        published_by=actor.id,
        access_token=access_token,
    )


def create_event(
    actor: CurrentUserResponse,
    payload: CommunityEventCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> CommunityEventResponse:
    """Publish a community event (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can publish community events.")
    return repo.create_community_event(
        title=payload.title.strip(),
        description=payload.description.strip(),
        location=payload.location.strip(),
        event_date=_ensure_utc(payload.event_date),
        organizer=payload.organizer.strip(),
        access_token=access_token,
    )


def create_contact(
    actor: CurrentUserResponse,
    payload: CommunityContactCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> CommunityContactResponse:
    """Add an important community contact (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can add community contacts.")
    return repo.create_community_contact(
        name=payload.name.strip(),
        role_title=payload.role_title.strip(),
        department=payload.department.strip(),
        phone=payload.phone.strip(),
        email=payload.email.strip() if payload.email else None,
        availability=payload.availability.strip(),
        is_emergency=payload.is_emergency,
        access_token=access_token,
    )


def get_resident_dashboard(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> ResidentDashboardSummary:
    """Compute live resident dashboard KPIs, breakdowns, announcements, and next booking."""
    scoped_resident = actor.id if actor.role == UserRole.RESIDENT else None
    family = repo.list_family_members(actor.id, access_token)
    complaints, _ = repo.list_complaints(
        resident_id=scoped_resident,
        complaint_status=None,
        category=None,
        limit=100,
        offset=0,
        access_token=access_token,
    )
    bookings, _ = repo.list_bookings(
        resident_id=scoped_resident,
        limit=100,
        offset=0,
        access_token=access_token,
    )
    groceries, _ = repo.list_grocery_requests(
        resident_id=scoped_resident,
        limit=100,
        offset=0,
        access_token=access_token,
    )
    marketplace_orders = repo.list_grocery_orders(
        resident_id=scoped_resident,
        access_token=access_token,
    )
    notices = repo.list_community_notices(access_token)
    notifications = repo.list_notifications(actor.id, limit=50, access_token=access_token)

    pending_statuses = {
        ComplaintStatus.SUBMITTED,
        ComplaintStatus.TRIAGED,
        ComplaintStatus.ASSIGNED,
        ComplaintStatus.IN_PROGRESS,
    }
    pending_complaints = [c for c in complaints if c.status in pending_statuses]
    open_groceries = [
        g
        for g in groceries
        if g.status in (GroceryRequestStatus.OPEN, GroceryRequestStatus.AGGREGATED)
    ]
    active_market_orders = [
        o
        for o in marketplace_orders
        if o.status
        in {
            MarketplaceOrderStatus.ORDER_PLACED,
            MarketplaceOrderStatus.CONFIRMED,
            MarketplaceOrderStatus.PROCESSING,
            MarketplaceOrderStatus.READY_FOR_DELIVERY,
        }
    ]

    now = datetime.now(timezone.utc)
    upcoming = sorted(
        [
            b
            for b in bookings
            if b.status == BookingStatus.CONFIRMED and _ensure_utc(b.end_at) >= now
        ],
        key=lambda b: _ensure_utc(b.start_at),
    )

    # Human-friendly status buckets for charts
    status_buckets = {
        "Pending": sum(
            1
            for c in complaints
            if c.status in (ComplaintStatus.SUBMITTED, ComplaintStatus.TRIAGED)
        ),
        "Assigned": sum(1 for c in complaints if c.status == ComplaintStatus.ASSIGNED),
        "In Progress": sum(1 for c in complaints if c.status == ComplaintStatus.IN_PROGRESS),
        "Completed": sum(
            1
            for c in complaints
            if c.status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED)
        ),
    }
    cat_counts: dict[str, int] = {}
    for c in complaints:
        key = c.category.value.replace("_", " ").title()
        cat_counts[key] = cat_counts.get(key, 0) + 1

    next_booking_dict = (
        upcoming[0].model_dump(mode="json") if upcoming else None
    )

    return ResidentDashboardSummary(
        total_family_members=len(family),
        active_service_requests=len(pending_complaints) + len(open_groceries) + len(active_market_orders),
        pending_maintenance_complaints=len(pending_complaints),
        upcoming_bookings=len(upcoming),
        unread_notifications=sum(1 for n in notifications if n.read_at is None),
        complaint_status_breakdown=[
            StatusBreakdownItem(label=k, count=v) for k, v in status_buckets.items()
        ],
        complaint_category_breakdown=[
            StatusBreakdownItem(label=k, count=v)
            for k, v in sorted(cat_counts.items(), key=lambda x: -x[1])
        ],
        recent_announcements=notices[:4],
        next_booking=next_booking_dict,
    )


def get_resident_activity(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[ResidentActivityItem]:
    """Assemble chronological resident service, booking, grocery, and visitor activity from DB."""
    scoped_resident = actor.id if actor.role == UserRole.RESIDENT else None
    complaints, _ = repo.list_complaints(
        resident_id=scoped_resident,
        complaint_status=None,
        category=None,
        limit=50,
        offset=0,
        access_token=access_token,
    )
    bookings, _ = repo.list_bookings(
        resident_id=scoped_resident,
        limit=50,
        offset=0,
        access_token=access_token,
    )
    groceries, _ = repo.list_grocery_requests(
        resident_id=scoped_resident,
        limit=50,
        offset=0,
        access_token=access_token,
    )
    orders = repo.list_group_orders(resident_id=scoped_resident, access_token=access_token)
    marketplace_orders = repo.list_grocery_orders(
        resident_id=scoped_resident, access_token=access_token
    )
    campaigns = repo.list_group_campaigns(access_token=access_token)
    apt_ids = [apt.id for apt in actor.apartments] if actor.role == UserRole.RESIDENT else None
    visitors, _ = repo.list_visitors(
        host_apartment_ids=apt_ids,
        visitor_status=None,
        limit=50,
        offset=0,
        access_token=access_token,
    )
    deliveries = (
        repo.list_deliveries(apartment_ids=apt_ids, limit=30, access_token=access_token)
        if apt_ids is None or len(apt_ids) > 0
        else []
    )

    items: list[ResidentActivityItem] = []

    for c in complaints:
        items.append(
            ResidentActivityItem(
                id=f"complaint-{c.id}",
                activity_type="maintenance",
                title=f"Maintenance: {c.category.value.replace('_', ' ').title()}",
                description=c.description,
                status=c.status.value,
                timestamp=_ensure_utc(c.updated_at),
                metadata={"apartment": c.apartment_label, "priority": c.priority.value},
            )
        )

    for b in bookings:
        items.append(
            ResidentActivityItem(
                id=f"booking-{b.id}",
                activity_type="booking",
                title=f"Facility Booking: {b.facility_name or 'Community Facility'}",
                description=b.purpose or f"Reserved slot starting {b.start_at.strftime('%Y-%m-%d %H:%M UTC')}",
                status=b.status.value,
                timestamp=_ensure_utc(b.created_at),
                metadata={"start_at": b.start_at.isoformat(), "end_at": b.end_at.isoformat()},
            )
        )

    for g in groceries:
        items.append(
            ResidentActivityItem(
                id=f"grocery-{g.id}",
                activity_type="grocery_request",
                title=f"Grocery Request: {g.product}",
                description=f"{g.quantity} {g.unit} requested for {g.requested_for.isoformat()}",
                status=g.status.value,
                timestamp=_ensure_utc(g.created_at),
                metadata={"requested_for": g.requested_for.isoformat()},
            )
        )

    for o in orders:
        items.append(
            ResidentActivityItem(
                id=f"order-{o.id}",
                activity_type="group_order",
                title=f"Group Order: {o.vendor_name or 'Community Vendor'}",
                description=f"Estimate ${o.total_estimate:.2f} · Approval: {o.approval_status}",
                status=o.order_status,
                timestamp=_ensure_utc(o.created_at),
                metadata={"source_type": o.source_type, "approval_status": o.approval_status},
            )
        )

    for v in visitors:
        items.append(
            ResidentActivityItem(
                id=f"visitor-{v.id}",
                activity_type="visitor",
                title=f"Visitor Pass: {v.visitor_name}",
                description=v.purpose,
                status=v.status.value,
                timestamp=_ensure_utc(v.created_at),
                metadata={"apartment": v.apartment_label},
            )
        )

    for mo in marketplace_orders:
        items.append(
            ResidentActivityItem(
                id=f"morder-{mo.id}",
                activity_type="grocery_order",
                title=f"Grocery Order {mo.order_reference}",
                description=f"{len(mo.items)} item(s) · ${mo.total_price:.2f} ({mo.fulfillment_type.value})",
                status=mo.status.value,
                timestamp=_ensure_utc(mo.created_at),
                metadata={"order_reference": mo.order_reference, "total_price": mo.total_price},
            )
        )

    for camp in campaigns:
        my_part = next((p for p in camp.participants if p.resident_id == actor.id), None)
        if actor.role == UserRole.RESIDENT and my_part is None:
            continue
        desc = (
            f"Your share: {my_part.quantity} {camp.unit} (~${my_part.estimated_cost:.2f})"
            if my_part
            else f"{camp.current_quantity}/{camp.target_quantity} {camp.unit} pledged"
        )
        items.append(
            ResidentActivityItem(
                id=f"campaign-{camp.id}",
                activity_type="group_campaign",
                title=f"Group Buy {camp.campaign_reference}: {camp.product_name or camp.title}",
                description=desc,
                status=camp.status.value,
                timestamp=_ensure_utc(my_part.joined_at if my_part else camp.created_at),
                metadata={"campaign_reference": camp.campaign_reference},
            )
        )

    for dlv in deliveries:
        items.append(
            ResidentActivityItem(
                id=f"delivery-{dlv.id}",
                activity_type="delivery",
                title=f"Gate Delivery: {dlv.vendor_or_carrier}",
                description=f"{dlv.delivery_type.value.title()} courier ({dlv.courier_name})",
                status=dlv.status.value,
                timestamp=_ensure_utc(dlv.received_at),
                metadata={"apartment": dlv.apartment_label},
            )
        )

    items.sort(key=lambda item: item.timestamp, reverse=True)
    return items[:60]
