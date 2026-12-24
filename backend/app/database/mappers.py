"""Row-to-schema mapping helpers for Supabase PostgREST responses."""

from typing import Any

from app.schemas.auth import ApartmentRecord
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintResponse,
    ComplaintStatus,
    TechnicianResponse,
    WorkOrderResponse,
    WorkOrderStatus,
)
from app.schemas.facility import BookingResponse, BookingStatus, FacilityResponse
from app.schemas.grocery import (
    GroceryRequestResponse,
    GroceryRequestStatus,
    GroupOrderItemResponse,
    GroupOrderResponse,
    OrderParticipantResponse,
    VendorQuoteResponse,
    VendorResponse,
)
from app.schemas.grocery_marketplace import (
    CampaignStatus,
    CartItemResponse,
    FulfillmentType,
    GroceryCategoryResponse,
    GroceryOrderItemResponse,
    GroceryOrderResponse,
    GroceryProductResponse,
    GroupCampaignParticipantResponse,
    GroupCampaignResponse,
    MarketplaceOrderStatus,
)
from app.schemas.platform import (
    AgentExecutionRecordResponse,
    AgentExecutionSummary,
    AIAgentResponse,
    ApprovalRequestResponse,
    ApprovalRequestType,
    ApprovalStatus,
    AuditLogResponse,
    NotificationPreferenceResponse,
    NotificationResponse,
    WorkflowDefinitionResponse,
    WorkflowExecutionResponse,
    WorkflowExecutionStepResponse,
    WorkflowStatus,
)
from app.schemas.resident import (
    CommunityContactResponse,
    CommunityEventResponse,
    CommunityNoticeResponse,
    FamilyMemberResponse,
    FamilyRelationship,
    NoticeCategory,
)
from app.schemas.security_ops import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    DeliveryResponse,
    DeliveryStatus,
    DeliveryType,
    SecurityAlertResponse,
)
from app.schemas.visitor import (
    VisitorCategory,
    VisitorEntryLogResponse,
    VisitorResponse,
    VisitorStatus,
)


def _first_nested(value: Any) -> dict[str, Any] | None:
    if isinstance(value, list):
        return value[0] if value else None
    if isinstance(value, dict):
        return value
    return None


def format_apartment_label(apartment_row: dict[str, Any] | None) -> str | None:
    """Format block and unit into a display label."""
    if not apartment_row:
        return None
    block = apartment_row.get("block")
    unit = apartment_row.get("unit_number")
    if block and unit:
        return f"Block {block} · {unit}"
    return None


def map_apartment(row: dict[str, Any]) -> ApartmentRecord:
    """Map an apartment DB row to ApartmentRecord."""
    return ApartmentRecord(
        id=str(row["id"]),
        block=row["block"],
        unit_number=row["unit_number"],
        floor_number=int(row["floor_number"]) if row.get("floor_number") is not None else None,
        status=row["status"],
    )


def map_complaint(row: dict[str, Any]) -> ComplaintResponse:
    """Map a complaint DB row to ComplaintResponse."""
    apt = _first_nested(row.get("apartments"))
    return ComplaintResponse(
        id=str(row["id"]),
        resident_id=str(row["resident_id"]),
        apartment_id=str(row["apartment_id"]),
        apartment_label=format_apartment_label(apt),
        category=ComplaintCategory(row["category"]),
        description=row["description"],
        priority=ComplaintPriority(row["priority"]),
        ai_suggested_priority=(
            ComplaintPriority(row["ai_suggested_priority"])
            if row.get("ai_suggested_priority")
            else None
        ),
        ai_suggested_category=(
            ComplaintCategory(row["ai_suggested_category"])
            if row.get("ai_suggested_category")
            else None
        ),
        ai_confidence=(
            float(row["ai_confidence"]) if row.get("ai_confidence") is not None else None
        ),
        ai_reason=row.get("ai_reason"),
        status=ComplaintStatus(row["status"]),
        image_urls=list(row.get("image_urls") or []),
        resolution_confirmed_by=(
            str(row["resolution_confirmed_by"])
            if row.get("resolution_confirmed_by")
            else None
        ),
        resolution_confirmed_at=row.get("resolution_confirmed_at"),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def map_technician(row: dict[str, Any]) -> TechnicianResponse:
    """Map a technician DB row with nested profile to TechnicianResponse."""
    prof = _first_nested(row.get("profiles"))
    return TechnicianResponse(
        id=str(row["id"]),
        profile_id=str(row["profile_id"]),
        display_name=(prof or {}).get("display_name", "Technician"),
        skills=list(row.get("skills") or []),
        availability_status=row["availability_status"],
        active=bool(row["active"]),
    )


def map_work_order(row: dict[str, Any]) -> WorkOrderResponse:
    """Map a work_orders DB row with nested technician/complaint metadata."""
    tech = _first_nested(row.get("technicians"))
    tech_prof = _first_nested(tech.get("profiles")) if tech else None
    comp = _first_nested(row.get("complaints"))
    apt = _first_nested(comp.get("apartments")) if comp else None

    return WorkOrderResponse(
        id=str(row["id"]),
        complaint_id=str(row["complaint_id"]),
        technician_id=str(row["technician_id"]),
        technician_name=(tech_prof or {}).get("display_name"),
        assigned_by=str(row["assigned_by"]),
        status=WorkOrderStatus(row["status"]),
        assigned_at=row["assigned_at"],
        resolved_at=row.get("resolved_at"),
        resolution_note=row.get("resolution_note"),
        complaint_description=(comp or {}).get("description"),
        complaint_category=(
            ComplaintCategory(comp["category"])
            if comp and comp.get("category")
            else None
        ),
        apartment_label=format_apartment_label(apt),
    )


def map_visitor(row: dict[str, Any]) -> VisitorResponse:
    """Map a visitors DB row to VisitorResponse."""
    apt = _first_nested(row.get("apartments"))
    raw_cat = row.get("visitor_category") or "guest"
    return VisitorResponse(
        id=str(row["id"]),
        host_apartment_id=str(row["host_apartment_id"]),
        apartment_label=format_apartment_label(apt),
        visitor_name=row["visitor_name"],
        mobile_number=row.get("mobile_number"),
        visitor_category=VisitorCategory(raw_cat),
        resident_name=row.get("resident_name"),
        purpose=row["purpose"],
        vehicle_number=row.get("vehicle_number"),
        photo_url=row.get("photo_url"),
        entry_reference=row.get("entry_reference"),
        expected_at=row["expected_at"],
        expiry_at=row["expiry_at"],
        status=VisitorStatus(row["status"]),
        checked_in_at=row.get("checked_in_at"),
        checked_out_at=row.get("checked_out_at"),
        created_by=str(row["created_by"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def map_visitor_entry_log(row: dict[str, Any]) -> VisitorEntryLogResponse:
    """Map a visitor_entry_logs DB row to VisitorEntryLogResponse."""
    vis = _first_nested(row.get("visitors"))
    apt = _first_nested(vis.get("apartments")) if vis else None
    return VisitorEntryLogResponse(
        id=str(row["id"]),
        visitor_id=str(row["visitor_id"]),
        visitor_name=(vis or {}).get("visitor_name"),
        apartment_label=format_apartment_label(apt),
        entry_reference=(vis or {}).get("entry_reference"),
        guard_profile_id=str(row["guard_profile_id"]),
        event_type=row["event_type"],
        event_at=row["event_at"],
    )


def map_grocery_request(row: dict[str, Any]) -> GroceryRequestResponse:
    """Map a grocery_requests DB row to GroceryRequestResponse."""
    apt = _first_nested(row.get("apartments"))
    return GroceryRequestResponse(
        id=str(row["id"]),
        resident_id=str(row["resident_id"]),
        apartment_id=str(row["apartment_id"]),
        apartment_label=format_apartment_label(apt),
        product=row["product"],
        quantity=float(row["quantity"]),
        unit=row["unit"],
        requested_for=row["requested_for"],
        status=GroceryRequestStatus(row["status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def map_vendor(row: dict[str, Any]) -> VendorResponse:
    """Map a vendors DB row to VendorResponse."""
    return VendorResponse(
        id=str(row["id"]),
        name=row["name"],
        location_area=row["location_area"],
        contact=row["contact"],
        source=row["source"],
        active=bool(row["active"]),
    )


def map_vendor_quote(row: dict[str, Any]) -> VendorQuoteResponse:
    """Map a vendor_quotes DB row to VendorQuoteResponse."""
    return VendorQuoteResponse(
        id=str(row["id"]),
        vendor_id=str(row["vendor_id"]),
        product=row["product"],
        unit=row["unit"],
        price=float(row["price"]),
        availability=bool(row["availability"]),
        quote_time=row["quote_time"],
        source_type=row["source_type"],
    )


def map_group_order(row: dict[str, Any]) -> GroupOrderResponse:
    """Map a group_orders DB row with nested vendor, items, and participants."""
    vendor = _first_nested(row.get("vendors"))
    items = [
        GroupOrderItemResponse(
            id=str(it["id"]),
            product=it["product"],
            quantity=float(it["quantity"]),
            unit=it["unit"],
            unit_price=float(it["unit_price"]),
            line_total=float(it["line_total"]),
        )
        for it in (row.get("group_order_items") or [])
    ]
    participants = [
        OrderParticipantResponse(
            id=str(p["id"]),
            resident_id=str(p["resident_id"]),
            quantity_share=p["quantity_share"],
            amount_share=float(p["amount_share"]),
            approval_status=p["approval_status"],
            approved_at=p.get("approved_at"),
        )
        for p in (row.get("order_participants") or [])
    ]
    return GroupOrderResponse(
        id=str(row["id"]),
        proposal_status=row["proposal_status"],
        vendor_id=str(row["vendor_id"]),
        vendor_name=(vendor or {}).get("name"),
        total_estimate=float(row["total_estimate"]),
        approval_status=row["approval_status"],
        order_status=row["order_status"],
        source_type=row.get("source_type", "demo"),
        expires_at=row["expires_at"],
        created_at=row["created_at"],
        items=items,
        participants=participants,
    )


def map_facility(row: dict[str, Any]) -> FacilityResponse:
    """Map a facilities DB row to FacilityResponse."""
    return FacilityResponse(
        id=str(row["id"]),
        name=row["name"],
        category=row.get("category") or "clubhouse",
        description=row.get("description") or "",
        location=row.get("location") or "Community Amenity Wing",
        image_urls=list(row.get("image_urls") or []),
        capacity=int(row["capacity"]),
        opening_hours=dict(row.get("opening_hours") or {"open": "06:00", "close": "22:00"}),
        booking_duration_minutes=int(row.get("booking_duration_minutes") or 60),
        booking_charge=float(row.get("booking_charge") or 0.0),
        booking_rules=row.get("booking_rules")
        or "Please vacate the facility on time and leave the space clean.",
        requires_approval=bool(row.get("requires_approval", False)),
        max_advance_days=int(row.get("max_advance_days") or 30),
        min_cancel_hours=int(row.get("min_cancel_hours") or 2),
        blocked_dates=list(row.get("blocked_dates") or []),
        active=bool(row["active"]),
    )


def map_booking(row: dict[str, Any]) -> BookingResponse:
    """Map a bookings DB row to BookingResponse."""
    fac = _first_nested(row.get("facilities"))
    return BookingResponse(
        id=str(row["id"]),
        facility_id=str(row["facility_id"]),
        facility_name=(fac or {}).get("name"),
        resident_id=str(row["resident_id"]),
        start_at=row["start_at"],
        end_at=row["end_at"],
        participants_count=int(row.get("participants_count") or 1),
        purpose=row.get("purpose"),
        booking_reference=row.get("booking_reference"),
        approval_note=row.get("approval_note"),
        status=BookingStatus(row["status"]),
        created_at=row["created_at"],
    )


def map_notification(row: dict[str, Any]) -> NotificationResponse:
    """Map a notifications DB row to NotificationResponse."""
    return NotificationResponse(
        id=str(row["id"]),
        recipient_id=str(row["recipient_id"]),
        channel=row["channel"],
        event_type=row["event_type"],
        category=row.get("category") or "general",
        priority=row.get("priority") or "normal",
        deep_link=row.get("deep_link"),
        dedupe_key=row.get("dedupe_key"),
        title=row["title"],
        body=row["body"],
        delivery_status=row["delivery_status"],
        safe_error_details=row.get("safe_error_details"),
        sent_at=row["sent_at"],
        read_at=row.get("read_at"),
    )


def map_notification_preference(row: dict[str, Any]) -> NotificationPreferenceResponse:
    """Map a notification_preferences DB row."""
    return NotificationPreferenceResponse(
        user_id=str(row["user_id"]),
        in_app_enabled=bool(row.get("in_app_enabled", True)),
        realtime_enabled=bool(row.get("realtime_enabled", True)),
        email_enabled=bool(row.get("email_enabled", False)),
        push_enabled=bool(row.get("push_enabled", False)),
        quiet_hours_start=row.get("quiet_hours_start"),
        quiet_hours_end=row.get("quiet_hours_end"),
        updated_at=row.get("updated_at"),
    )


def map_ai_agent(row: dict[str, Any]) -> AIAgentResponse:
    """Map an ai_agents DB row."""
    return AIAgentResponse(
        id=str(row["id"]),
        agent_key=row["agent_key"],
        display_name=row["display_name"],
        domain=row["domain"],
        description=row.get("description") or "",
        responsibilities=list(row.get("responsibilities") or []),
        enabled=bool(row.get("enabled", True)),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


def map_agent_execution_record(row: dict[str, Any]) -> AgentExecutionRecordResponse:
    """Map an agent_executions DB row."""
    return AgentExecutionRecordResponse(
        id=str(row["id"]),
        execution_id=str(row["execution_id"]),
        actor_id=str(row["actor_id"]),
        actor_role=row["actor_role"],
        domain=row["domain"],
        specialist_agent=row["specialist_agent"],
        intent=row["intent"],
        trigger_event=row.get("trigger_event"),
        llm_mode=row.get("llm_mode") or "deterministic_fallback",
        approval_state=row.get("approval_state") or "not_required",
        status=row["status"],
        summary=row.get("summary") or "",
        duration_ms=int(row.get("duration_ms") or 0),
        started_at=row["started_at"],
        finished_at=row.get("finished_at"),
    )


def map_workflow_definition(row: dict[str, Any]) -> WorkflowDefinitionResponse:
    """Map a workflow_definitions DB row."""
    return WorkflowDefinitionResponse(
        id=str(row["id"]),
        workflow_key=row["workflow_key"],
        name=row["name"],
        description=row.get("description") or "",
        trigger_event=row["trigger_event"],
        agent_key=row["agent_key"],
        enabled=bool(row.get("enabled", True)),
        steps_config=list(row.get("steps_config") or []),
        max_retries=int(row.get("max_retries") or 2),
        created_at=row.get("created_at"),
    )


def map_workflow_step(row: dict[str, Any]) -> WorkflowExecutionStepResponse:
    """Map a workflow_execution_steps DB row."""
    return WorkflowExecutionStepResponse(
        id=str(row["id"]),
        workflow_execution_id=str(row["workflow_execution_id"]),
        step_order=int(row["step_order"]),
        step_name=row["step_name"],
        action_type=row["action_type"],
        agent_key=row.get("agent_key"),
        tool_name=row.get("tool_name"),
        status=row["status"],
        input_summary=dict(row.get("input_summary") or {}),
        output_summary=dict(row.get("output_summary") or {}),
        error_message=row.get("error_message"),
        duration_ms=int(row.get("duration_ms") or 0),
        started_at=row["started_at"],
        finished_at=row.get("finished_at"),
    )


def map_workflow_execution(row: dict[str, Any]) -> WorkflowExecutionResponse:
    """Map a workflow_executions DB row joined with steps."""
    steps = [
        map_workflow_step(s)
        for s in sorted(
            row.get("workflow_execution_steps") or [],
            key=lambda item: int(item.get("step_order") or 0),
        )
    ]
    return WorkflowExecutionResponse(
        id=str(row["id"]),
        workflow_id=str(row["workflow_id"]) if row.get("workflow_id") else None,
        workflow_key=row["workflow_key"],
        trigger_event=row["trigger_event"],
        entity_type=row["entity_type"],
        entity_id=row["entity_id"],
        actor_id=str(row["actor_id"]),
        idempotency_key=row.get("idempotency_key"),
        status=WorkflowStatus(row["status"]),
        retry_count=int(row.get("retry_count") or 0),
        max_retries=int(row.get("max_retries") or 2),
        error_message=row.get("error_message"),
        context=dict(row.get("context") or {}),
        started_at=row["started_at"],
        finished_at=row.get("finished_at"),
        created_at=row["created_at"],
        steps=steps,
    )


def map_approval_request(row: dict[str, Any]) -> ApprovalRequestResponse:
    """Map an approval_requests DB row."""
    return ApprovalRequestResponse(
        id=str(row["id"]),
        workflow_execution_id=(
            str(row["workflow_execution_id"]) if row.get("workflow_execution_id") else None
        ),
        request_type=ApprovalRequestType(row["request_type"]),
        entity_type=row["entity_type"],
        entity_id=row["entity_id"],
        title=row["title"],
        description=row.get("description") or "",
        requested_by=str(row["requested_by"]) if row.get("requested_by") else None,
        assigned_role=row.get("assigned_role") or "admin",
        target_user_id=str(row["target_user_id"]) if row.get("target_user_id") else None,
        status=ApprovalStatus(row["status"]),
        decision_note=row.get("decision_note"),
        decided_by=str(row["decided_by"]) if row.get("decided_by") else None,
        decided_at=row.get("decided_at"),
        metadata=dict(row.get("metadata") or {}),
        created_at=row["created_at"],
    )


def map_audit_log(row: dict[str, Any]) -> AuditLogResponse:
    """Map an audit_logs DB row to AuditLogResponse."""
    return AuditLogResponse(
        id=str(row["id"]),
        actor_id=str(row["actor_id"]),
        action=row["action"],
        entity_type=row["entity_type"],
        entity_id=row["entity_id"],
        timestamp=row["timestamp"],
        metadata=dict(row.get("metadata") or {}),
    )


def map_agent_log(row: dict[str, Any]) -> AgentExecutionSummary:
    """Map an agent_execution_logs DB row to AgentExecutionSummary."""
    return AgentExecutionSummary(
        id=str(row["id"]),
        execution_id=str(row["execution_id"]),
        actor_id=str(row["actor_id"]),
        agent=row["agent"],
        tool=row["tool"],
        status=row["status"],
        input_summary=dict(row.get("input_summary") or {}),
        safe_result_summary=dict(row.get("safe_result_summary") or {}),
        error_code=row.get("error_code"),
        started_at=row["started_at"],
        finished_at=row.get("finished_at"),
    )


def map_family_member(row: dict[str, Any]) -> FamilyMemberResponse:
    """Map a family_members DB row to FamilyMemberResponse."""
    return FamilyMemberResponse(
        id=str(row["id"]),
        resident_id=str(row["resident_id"]),
        apartment_id=str(row["apartment_id"]) if row.get("apartment_id") else None,
        full_name=row["full_name"],
        relationship=FamilyRelationship(row["relationship"]),
        age=int(row["age"]) if row.get("age") is not None else None,
        phone=row.get("phone"),
        created_at=row["created_at"],
    )


def map_community_notice(row: dict[str, Any]) -> CommunityNoticeResponse:
    """Map a community_notices DB row to CommunityNoticeResponse."""
    return CommunityNoticeResponse(
        id=str(row["id"]),
        title=row["title"],
        content=row["content"],
        category=NoticeCategory(row["category"]),
        pinned=bool(row.get("pinned", False)),
        published_by=str(row["published_by"]) if row.get("published_by") else None,
        created_at=row["created_at"],
    )


def map_community_event(row: dict[str, Any]) -> CommunityEventResponse:
    """Map a community_events DB row to CommunityEventResponse."""
    return CommunityEventResponse(
        id=str(row["id"]),
        title=row["title"],
        description=row.get("description") or "",
        location=row["location"],
        event_date=row["event_date"],
        organizer=row.get("organizer") or "Community Management",
        created_at=row["created_at"],
    )


def map_community_contact(row: dict[str, Any]) -> CommunityContactResponse:
    """Map a community_contacts DB row to CommunityContactResponse."""
    return CommunityContactResponse(
        id=str(row["id"]),
        name=row["name"],
        role_title=row["role_title"],
        department=row["department"],
        phone=row["phone"],
        email=row.get("email"),
        availability=row.get("availability") or "24/7",
        is_emergency=bool(row.get("is_emergency", False)),
        created_at=row["created_at"],
    )


def map_delivery(row: dict[str, Any]) -> DeliveryResponse:
    """Map a deliveries DB row to DeliveryResponse."""
    apt = _first_nested(row.get("apartments"))
    return DeliveryResponse(
        id=str(row["id"]),
        apartment_id=str(row["apartment_id"]),
        apartment_label=format_apartment_label(apt),
        resident_name=row.get("resident_name"),
        delivery_type=DeliveryType(row.get("delivery_type") or "courier"),
        vendor_or_carrier=row["vendor_or_carrier"],
        courier_name=row["courier_name"],
        courier_mobile=row.get("courier_mobile"),
        tracking_reference=row.get("tracking_reference"),
        notes=row.get("notes"),
        status=DeliveryStatus(row.get("status") or "at_gate"),
        recorded_by=str(row["recorded_by"]),
        received_at=row["received_at"],
        collected_at=row.get("collected_at"),
    )


def map_security_alert(row: dict[str, Any]) -> SecurityAlertResponse:
    """Map a security_alerts DB row to SecurityAlertResponse."""
    return SecurityAlertResponse(
        id=str(row["id"]),
        title=row["title"],
        description=row["description"],
        alert_type=AlertType(row.get("alert_type") or "suspicious_activity"),
        severity=AlertSeverity(row.get("severity") or "high"),
        location=row["location"],
        status=AlertStatus(row.get("status") or "open"),
        reported_by=str(row["reported_by"]),
        resolved_by=str(row["resolved_by"]) if row.get("resolved_by") else None,
        created_at=row["created_at"],
        resolved_at=row.get("resolved_at"),
    )


def map_grocery_category(row: dict[str, Any]) -> GroceryCategoryResponse:
    """Map grocery_categories DB row."""
    return GroceryCategoryResponse(
        id=str(row["id"]),
        slug=row["slug"],
        name=row["name"],
        description=row.get("description") or "",
        sort_order=int(row.get("sort_order") or 0),
    )


def map_grocery_product(row: dict[str, Any]) -> GroceryProductResponse:
    """Map grocery_products DB row joined with category and inventory."""
    cat = _first_nested(row.get("grocery_categories"))
    inv = _first_nested(row.get("inventory"))
    return GroceryProductResponse(
        id=str(row["id"]),
        category_id=str(row["category_id"]),
        category_slug=(cat or {}).get("slug"),
        category_name=(cat or {}).get("name"),
        name=row["name"],
        description=row.get("description") or "",
        unit=row["unit"],
        price=float(row["price"]),
        bulk_price=float(row["bulk_price"]),
        min_bulk_quantity=float(row.get("min_bulk_quantity") or 10.0),
        stock_quantity=float((inv or {}).get("stock_quantity") or 0.0),
        reserved_quantity=float((inv or {}).get("reserved_quantity") or 0.0),
        image_url=row.get("image_url"),
        active=bool(row.get("active", True)),
    )


def map_cart_item(row: dict[str, Any]) -> CartItemResponse:
    """Map shopping_carts row joined with product & inventory."""
    prod = _first_nested(row.get("grocery_products")) or {}
    inv = _first_nested(prod.get("inventory")) or {}
    qty = float(row["quantity"])
    price = float(prod.get("price") or 0.0)
    return CartItemResponse(
        id=str(row["id"]),
        product_id=str(row["product_id"]),
        product_name=prod.get("name") or "Product",
        unit=prod.get("unit") or "unit",
        unit_price=price,
        quantity=qty,
        line_total=round(qty * price, 2),
        stock_quantity=float(inv.get("stock_quantity") or 0.0),
        image_url=prod.get("image_url"),
    )


def map_grocery_order(row: dict[str, Any]) -> GroceryOrderResponse:
    """Map grocery_orders row with items and apartment."""
    apt = _first_nested(row.get("apartments"))
    items = [
        GroceryOrderItemResponse(
            id=str(it["id"]),
            product_id=str(it["product_id"]),
            product_name=it["product_name"],
            unit=it["unit"],
            quantity=float(it["quantity"]),
            unit_price=float(it["unit_price"]),
            line_total=float(it["line_total"]),
        )
        for it in (row.get("grocery_order_items") or [])
    ]
    return GroceryOrderResponse(
        id=str(row["id"]),
        order_reference=row["order_reference"],
        resident_id=str(row["resident_id"]),
        apartment_id=str(row["apartment_id"]),
        apartment_label=format_apartment_label(apt),
        fulfillment_type=FulfillmentType(row.get("fulfillment_type") or "delivery"),
        subtotal=float(row["subtotal"]),
        delivery_charge=float(row.get("delivery_charge") or 0.0),
        total_price=float(row["total_price"]),
        status=MarketplaceOrderStatus(row.get("status") or "order_placed"),
        notes=row.get("notes"),
        created_at=row["created_at"],
        items=items,
    )


def map_group_campaign(row: dict[str, Any]) -> GroupCampaignResponse:
    """Map group_purchase_campaigns row with product & participants."""
    prod = _first_nested(row.get("grocery_products")) or {}
    target = float(row["target_quantity"])
    current = float(row.get("current_quantity") or 0.0)
    unit_price = float(row["unit_price"])
    bulk_price = float(row["bulk_unit_price"])
    progress = min(100.0, round((current / target) * 100.0, 1)) if target > 0 else 0.0
    savings = (
        round(((unit_price - bulk_price) / unit_price) * 100.0, 1)
        if unit_price > 0 and bulk_price <= unit_price
        else 0.0
    )
    participants = [
        GroupCampaignParticipantResponse(
            id=str(p["id"]),
            resident_id=str(p["resident_id"]),
            quantity=float(p["quantity"]),
            estimated_cost=float(p["estimated_cost"]),
            approval_status=p.get("approval_status") or "approved",
            joined_at=p["joined_at"],
        )
        for p in (row.get("group_purchase_participants") or [])
    ]
    return GroupCampaignResponse(
        id=str(row["id"]),
        campaign_reference=row["campaign_reference"],
        product_id=str(row["product_id"]),
        product_name=prod.get("name"),
        title=row["title"],
        target_quantity=target,
        current_quantity=current,
        progress_percent=progress,
        unit=row["unit"],
        unit_price=unit_price,
        bulk_unit_price=bulk_price,
        savings_percent=savings,
        status=CampaignStatus(row.get("status") or "open"),
        recommended_by_ai=bool(row.get("recommended_by_ai", False)),
        ai_rationale=row.get("ai_rationale"),
        expires_at=row["expires_at"],
        approved_by=str(row["approved_by"]) if row.get("approved_by") else None,
        approved_at=row.get("approved_at"),
        created_at=row["created_at"],
        participants=participants,
    )
