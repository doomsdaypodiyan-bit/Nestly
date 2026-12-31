"""Repository protocol and Supabase PostgREST implementation."""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Protocol
from uuid import uuid4
from fastapi import status

from app.agents.defaults import DEFAULT_AI_AGENTS, DEFAULT_WORKFLOW_DEFINITIONS
from app.core.config import Settings
from app.core.security import ApiError
from app.database.mappers import (
    map_agent_execution_record,
    map_agent_log,
    map_ai_agent,
    map_apartment,
    map_approval_request,
    map_audit_log,
    map_booking,
    map_cart_item,
    map_community_contact,
    map_community_event,
    map_community_notice,
    map_complaint,
    map_delivery,
    map_facility,
    map_family_member,
    map_grocery_category,
    map_grocery_order,
    map_grocery_product,
    map_grocery_request,
    map_group_campaign,
    map_group_order,
    map_notification,
    map_notification_preference,
    map_security_alert,
    map_technician,
    map_vendor,
    map_vendor_quote,
    map_visitor,
    map_visitor_entry_log,
    map_work_order,
    map_workflow_definition,
    map_workflow_execution,
    map_workflow_step,
)
from app.database.supabase_client import create_server_supabase_client, _has_service_role_key
from app.schemas.auth import (
    AccountStatus,
    ApartmentRecord,
    ApartmentSummary,
    CurrentUserResponse,
    StaffInviteResponse,
    UserRole,
)
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintResponse,
    ComplaintStatus,
    TechnicianResponse,
    WorkOrderResponse,
    WorkOrderStatus,
)
from app.schemas.facility import (
    BookingResponse,
    BookingStatus,
    FacilityCreate,
    FacilityResponse,
    FacilityUpdate,
)
from app.schemas.grocery import (
    GroceryRequestResponse,
    GroupOrderResponse,
    ParticipantApprovalDecision,
    VendorQuoteResponse,
    VendorResponse,
)
from app.schemas.grocery_marketplace import (
    CampaignStatus,
    CartItemResponse,
    FulfillmentType,
    GroceryCategoryResponse,
    GroceryOrderResponse,
    GroceryProductCreate,
    GroceryProductResponse,
    GroceryProductUpdate,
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
    NotificationPreferenceUpdate,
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
    ApprovalDecision,
    VisitorCategory,
    VisitorEntryLogResponse,
    VisitorResponse,
    VisitorStatus,
)

COMPLAINT_SELECT = (
    "id, resident_id, apartment_id, category, description, priority, "
    "ai_suggested_priority, ai_suggested_category, ai_confidence, ai_reason, "
    "status, image_urls, resolution_confirmed_by, resolution_confirmed_at, created_at, updated_at, "
    "apartments(block, unit_number)"
)
WORK_ORDER_SELECT = (
    "id, complaint_id, technician_id, assigned_by, status, assigned_at, "
    "resolved_at, resolution_note, technicians(profiles(display_name)), "
    "complaints(description, category, apartments(block, unit_number))"
)
VISITOR_SELECT = (
    "id, host_apartment_id, visitor_name, mobile_number, visitor_category, "
    "resident_name, purpose, vehicle_number, photo_url, entry_reference, "
    "expected_at, expiry_at, status, checked_in_at, checked_out_at, "
    "created_by, created_at, updated_at, apartments(block, unit_number)"
)
VISITOR_LOG_SELECT = (
    "id, visitor_id, guard_profile_id, event_type, event_at, "
    "visitors(visitor_name, entry_reference, apartments(block, unit_number))"
)
DELIVERY_SELECT = (
    "id, apartment_id, resident_name, delivery_type, vendor_or_carrier, "
    "courier_name, courier_mobile, tracking_reference, notes, status, "
    "recorded_by, received_at, collected_at, apartments(block, unit_number)"
)
GROCERY_SELECT = (
    "id, resident_id, apartment_id, product, quantity, unit, requested_for, "
    "status, created_at, updated_at, apartments(block, unit_number)"
)
GROUP_ORDER_SELECT = (
    "id, proposal_status, vendor_id, total_estimate, approval_status, order_status, "
    "source_type, expires_at, created_at, vendors(name), "
    "group_order_items(id, product, quantity, unit, unit_price, line_total), "
    "order_participants(id, resident_id, quantity_share, amount_share, approval_status, approved_at)"
)
BOOKING_SELECT = (
    "id, facility_id, resident_id, start_at, end_at, participants_count, "
    "purpose, booking_reference, approval_note, status, created_at, "
    "facilities(name)"
)
FACILITY_SELECT = (
    "id, name, category, description, location, image_urls, capacity, "
    "opening_hours, booking_duration_minutes, booking_charge, booking_rules, "
    "requires_approval, max_advance_days, min_cancel_hours, blocked_dates, active"
)


class DataRepository(Protocol):
    """Data access contract shared by Supabase and test repositories."""

    def get_user_profile(
        self,
        user_id: str,
        email: str | None,
        access_token: str | None = None,
        email_verified: bool | None = None,
    ) -> CurrentUserResponse | None: ...

    def ensure_resident_profile(
        self,
        user_id: str,
        email: str | None,
        display_name: str | None = None,
        avatar_url: str | None = None,
        access_token: str | None = None,
        email_verified: bool = True,
    ) -> CurrentUserResponse | None: ...

    def update_user_profile(
        self,
        user_id: str,
        email: str | None,
        display_name: str | None,
        phone: str | None,
        avatar_url: str | None = None,
        skills: list[str] | None = None,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None: ...

    def list_all_users(
        self, access_token: str | None = None
    ) -> list[CurrentUserResponse]: ...

    def list_staff_invitations(
        self, access_token: str | None = None
    ) -> list[StaffInviteResponse]: ...

    def create_staff_invitation(
        self,
        email: str,
        role: UserRole,
        invited_by: str,
        display_name: str | None = None,
        skills: list[str] | None = None,
        redirect_url: str | None = None,
        access_token: str | None = None,
    ) -> StaffInviteResponse: ...

    def revoke_staff_invitation(
        self, invitation_id: str, access_token: str | None = None
    ) -> bool: ...

    def update_user_status(
        self,
        user_id: str,
        new_status: AccountStatus,
        reason: str | None,
        reviewed_by: str,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None: ...

    def update_user_role(
        self,
        user_id: str,
        new_role: UserRole,
        skills: list[str] | None,
        reviewed_by: str,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None: ...

    def list_apartments(
        self, resident_id: str | None = None, access_token: str | None = None
    ) -> list[ApartmentRecord]: ...

    def list_available_apartments(
        self, access_token: str | None = None
    ) -> list[ApartmentRecord]: ...

    def list_residents(
        self, access_token: str | None = None
    ) -> list[CurrentUserResponse]: ...

    def link_resident_apartment(
        self,
        user_id: str,
        email: str | None,
        apartment_id: str,
        relationship: str,
        require_unassigned: bool = True,
        access_token: str | None = None,
    ) -> CurrentUserResponse: ...

    def is_active_resident_of(
        self, user_id: str, apartment_id: str, access_token: str | None = None
    ) -> bool: ...

    def create_complaint(
        self,
        resident_id: str,
        apartment_id: str,
        category: ComplaintCategory,
        description: str,
        priority: ComplaintPriority,
        image_urls: list[str] | None = None,
        access_token: str | None = None,
    ) -> ComplaintResponse: ...

    def list_complaints(
        self,
        resident_id: str | None,
        complaint_status: ComplaintStatus | None,
        category: ComplaintCategory | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[ComplaintResponse], int]: ...

    def get_complaint_by_id(
        self, complaint_id: str, access_token: str | None = None
    ) -> ComplaintResponse | None: ...

    def update_complaint(
        self,
        complaint_id: str,
        complaint_status: ComplaintStatus | None,
        priority: ComplaintPriority | None,
        access_token: str | None = None,
    ) -> ComplaintResponse | None: ...

    def list_technicians(
        self, access_token: str | None = None
    ) -> list[TechnicianResponse]: ...

    def get_technician_by_id(
        self, technician_id: str, access_token: str | None = None
    ) -> TechnicianResponse | None: ...

    def get_technician_by_profile_id(
        self, profile_id: str, access_token: str | None = None
    ) -> TechnicianResponse | None: ...

    def create_work_order(
        self,
        complaint_id: str,
        technician_id: str,
        assigned_by: str,
        access_token: str | None = None,
    ) -> WorkOrderResponse: ...

    def list_work_orders(
        self,
        technician_id: str | None,
        work_status: WorkOrderStatus | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[WorkOrderResponse], int]: ...

    def get_work_order_by_id(
        self, work_order_id: str, access_token: str | None = None
    ) -> WorkOrderResponse | None: ...

    def update_work_order_status(
        self,
        work_order_id: str,
        new_status: WorkOrderStatus,
        resolution_note: str | None,
        access_token: str | None = None,
    ) -> WorkOrderResponse | None: ...

    def create_visitor(
        self,
        host_apartment_id: str,
        visitor_name: str,
        purpose: str,
        expected_at: datetime,
        expiry_at: datetime,
        created_by: str,
        mobile_number: str | None = None,
        visitor_category: VisitorCategory = VisitorCategory.GUEST,
        resident_name: str | None = None,
        vehicle_number: str | None = None,
        photo_url: str | None = None,
        entry_reference: str | None = None,
        access_token: str | None = None,
    ) -> VisitorResponse: ...

    def list_visitors(
        self,
        host_apartment_ids: list[str] | None,
        visitor_status: VisitorStatus | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[VisitorResponse], int]: ...

    def get_visitor_by_id(
        self, visitor_id: str, access_token: str | None = None
    ) -> VisitorResponse | None: ...

    def record_visitor_approval(
        self,
        visitor_id: str,
        resident_id: str,
        decision: ApprovalDecision,
        expires_at: datetime,
        note: str | None,
        access_token: str | None = None,
    ) -> VisitorResponse: ...

    def record_visitor_gate_event(
        self,
        visitor_id: str,
        guard_profile_id: str,
        event_type: str,
        new_visitor_status: VisitorStatus,
        access_token: str | None = None,
    ) -> VisitorEntryLogResponse: ...

    def create_grocery_request(
        self,
        resident_id: str,
        apartment_id: str,
        product: str,
        quantity: float,
        unit: str,
        requested_for: date,
        access_token: str | None = None,
    ) -> GroceryRequestResponse: ...

    def list_grocery_requests(
        self,
        resident_id: str | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[GroceryRequestResponse], int]: ...

    def list_vendors(
        self, access_token: str | None = None
    ) -> list[VendorResponse]: ...

    def list_vendor_quotes(
        self, vendor_id: str, access_token: str | None = None
    ) -> list[VendorQuoteResponse]: ...

    def list_group_orders(
        self, resident_id: str | None, access_token: str | None = None
    ) -> list[GroupOrderResponse]: ...

    def get_group_order_by_id(
        self, order_id: str, access_token: str | None = None
    ) -> GroupOrderResponse | None: ...

    def record_group_order_decision(
        self,
        order_id: str,
        resident_id: str,
        decision: ParticipantApprovalDecision,
        access_token: str | None = None,
    ) -> GroupOrderResponse: ...

    def list_facilities(
        self, include_inactive: bool = False, access_token: str | None = None
    ) -> list[FacilityResponse]: ...

    def create_facility(
        self, payload: FacilityCreate, access_token: str | None = None
    ) -> FacilityResponse: ...

    def update_facility(
        self,
        facility_id: str,
        payload: FacilityUpdate,
        access_token: str | None = None,
    ) -> FacilityResponse | None: ...

    def get_facility_by_id(
        self, facility_id: str, access_token: str | None = None
    ) -> FacilityResponse | None: ...

    def list_confirmed_bookings_for_window(
        self,
        facility_id: str,
        window_start: datetime,
        window_end: datetime,
        access_token: str | None = None,
    ) -> list[BookingResponse]: ...

    def create_booking(
        self,
        facility_id: str,
        resident_id: str,
        start_at: datetime,
        end_at: datetime,
        purpose: str | None,
        participants_count: int = 1,
        booking_reference: str | None = None,
        initial_status: BookingStatus = BookingStatus.CONFIRMED,
        access_token: str | None = None,
    ) -> BookingResponse: ...

    def review_booking(
        self,
        booking_id: str,
        new_status: BookingStatus,
        reviewed_by: str,
        approval_note: str | None,
        access_token: str | None = None,
    ) -> BookingResponse | None: ...

    def list_bookings(
        self,
        resident_id: str | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[BookingResponse], int]: ...

    def get_booking_by_id(
        self, booking_id: str, access_token: str | None = None
    ) -> BookingResponse | None: ...

    def cancel_booking(
        self, booking_id: str, access_token: str | None = None
    ) -> BookingResponse | None: ...

    def save_complaint_ai_suggestion(
        self,
        complaint_id: str,
        suggested_category: ComplaintCategory,
        suggested_priority: ComplaintPriority,
        confidence: float,
        reason: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None: ...

    def confirm_complaint_resolution(
        self,
        complaint_id: str,
        confirmed_by: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None: ...

    def list_resident_ids_for_apartment(
        self, apartment_id: str, access_token: str | None = None
    ) -> list[str]: ...

    def list_all_vendor_quotes(
        self, product_query: str | None = None, access_token: str | None = None
    ) -> list[VendorQuoteResponse]: ...

    def create_group_order_proposal(
        self,
        vendor_id: str,
        product: str,
        total_quantity: float,
        unit: str,
        unit_price: float,
        source_type: str,
        expires_at: datetime,
        shares: list[dict[str, Any]],
        price_snapshot_hash: str,
        request_ids: list[str],
        access_token: str | None = None,
    ) -> GroupOrderResponse: ...

    def update_group_order_status(
        self, order_id: str, order_status: str, access_token: str | None = None
    ) -> GroupOrderResponse | None: ...

    def update_group_order_price_invalidate_approvals(
        self,
        order_id: str,
        new_total_estimate: float,
        price_snapshot_hash: str,
        access_token: str | None = None,
    ) -> GroupOrderResponse | None: ...

    def mark_booking_reminder_sent(
        self, booking_id: str, access_token: str | None = None
    ) -> None: ...

    def create_notification(
        self,
        recipient_id: str,
        channel: str,
        event_type: str,
        title: str,
        body: str,
        delivery_status: str = "sent",
        safe_error_details: str | None = None,
        category: str = "general",
        priority: str = "normal",
        deep_link: str | None = None,
        dedupe_key: str | None = None,
        access_token: str | None = None,
    ) -> NotificationResponse: ...

    def notification_exists_by_dedupe_key(
        self, recipient_id: str, dedupe_key: str, access_token: str | None = None
    ) -> bool: ...

    def list_notifications(
        self, recipient_id: str, limit: int = 30, access_token: str | None = None
    ) -> list[NotificationResponse]: ...

    def mark_notification_read(
        self, notification_id: str, recipient_id: str, access_token: str | None = None
    ) -> NotificationResponse | None: ...

    def mark_all_notifications_read(
        self, recipient_id: str, access_token: str | None = None
    ) -> int: ...

    def get_notification_preferences(
        self, user_id: str, access_token: str | None = None
    ) -> NotificationPreferenceResponse: ...

    def upsert_notification_preferences(
        self,
        user_id: str,
        payload: NotificationPreferenceUpdate,
        access_token: str | None = None,
    ) -> NotificationPreferenceResponse: ...

    def list_ai_agents(
        self, access_token: str | None = None
    ) -> list[AIAgentResponse]: ...

    def get_ai_agent(
        self, agent_key: str, access_token: str | None = None
    ) -> AIAgentResponse | None: ...

    def set_ai_agent_enabled(
        self, agent_key: str, enabled: bool, access_token: str | None = None
    ) -> AIAgentResponse | None: ...

    def record_agent_execution(
        self,
        execution_id: str,
        actor_id: str,
        actor_role: str,
        domain: str,
        specialist_agent: str,
        intent: str,
        trigger_event: str | None,
        llm_mode: str,
        approval_state: str,
        exec_status: str,
        summary: str,
        duration_ms: int,
        started_at: datetime,
        finished_at: datetime,
        access_token: str | None = None,
    ) -> AgentExecutionRecordResponse: ...

    def list_agent_executions(
        self,
        actor_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[AgentExecutionRecordResponse]: ...

    def list_workflow_definitions(
        self, access_token: str | None = None
    ) -> list[WorkflowDefinitionResponse]: ...

    def get_workflow_execution_by_idempotency(
        self, idempotency_key: str, access_token: str | None = None
    ) -> WorkflowExecutionResponse | None: ...

    def create_workflow_execution(
        self,
        workflow_id: str | None,
        workflow_key: str,
        trigger_event: str,
        entity_type: str,
        entity_id: str,
        actor_id: str,
        idempotency_key: str | None,
        max_retries: int,
        context: dict[str, Any],
        access_token: str | None = None,
    ) -> WorkflowExecutionResponse: ...

    def update_workflow_execution(
        self,
        execution_id: str,
        new_status: WorkflowStatus,
        retry_count: int | None = None,
        error_message: str | None = None,
        finished: bool = False,
        access_token: str | None = None,
    ) -> WorkflowExecutionResponse | None: ...

    def list_workflow_executions(
        self,
        actor_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[WorkflowExecutionResponse]: ...

    def get_workflow_execution_by_id(
        self, execution_id: str, access_token: str | None = None
    ) -> WorkflowExecutionResponse | None: ...

    def create_workflow_step(
        self,
        workflow_execution_id: str,
        step_order: int,
        step_name: str,
        action_type: str,
        agent_key: str | None,
        tool_name: str | None,
        step_status: str,
        input_summary: dict[str, Any],
        output_summary: dict[str, Any],
        error_message: str | None = None,
        duration_ms: int = 0,
        finished: bool = True,
        access_token: str | None = None,
    ) -> WorkflowExecutionStepResponse: ...

    def create_approval_request(
        self,
        workflow_execution_id: str | None,
        request_type: ApprovalRequestType,
        entity_type: str,
        entity_id: str,
        title: str,
        description: str,
        requested_by: str | None,
        assigned_role: str,
        target_user_id: str | None,
        metadata: dict[str, Any] | None = None,
        access_token: str | None = None,
    ) -> ApprovalRequestResponse: ...

    def list_approval_requests(
        self,
        assigned_role: str | None = None,
        target_user_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[ApprovalRequestResponse]: ...

    def get_approval_request_by_id(
        self, approval_id: str, access_token: str | None = None
    ) -> ApprovalRequestResponse | None: ...

    def decide_approval_request(
        self,
        approval_id: str,
        decision: ApprovalStatus,
        decided_by: str,
        note: str | None = None,
        access_token: str | None = None,
    ) -> ApprovalRequestResponse | None: ...

    def record_audit_log(
        self,
        actor_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        metadata: dict[str, Any] | None = None,
        access_token: str | None = None,
    ) -> AuditLogResponse: ...

    def list_audit_logs(
        self, limit: int = 50, access_token: str | None = None
    ) -> list[AuditLogResponse]: ...

    def record_agent_log(
        self,
        execution_id: str,
        actor_id: str,
        agent: str,
        tool: str,
        exec_status: str,
        input_summary: dict[str, Any],
        safe_result_summary: dict[str, Any],
        error_code: str | None = None,
        idempotency_key: str | None = None,
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
        access_token: str | None = None,
    ) -> AgentExecutionSummary: ...

    def list_agent_logs(
        self,
        actor_id: str | None = None,
        execution_id: str | None = None,
        limit: int = 100,
        access_token: str | None = None,
    ) -> list[AgentExecutionSummary]: ...

    def get_idempotency_record(
        self, idempotency_key: str, actor_id: str, access_token: str | None = None
    ) -> dict[str, Any] | None: ...

    def save_idempotency_record(
        self,
        idempotency_key: str,
        actor_id: str,
        tool_name: str,
        result_json: dict[str, Any],
        access_token: str | None = None,
    ) -> None: ...

    def list_family_members(
        self, resident_id: str, access_token: str | None = None
    ) -> list[FamilyMemberResponse]: ...

    def create_family_member(
        self,
        resident_id: str,
        apartment_id: str | None,
        full_name: str,
        relationship: FamilyRelationship,
        age: int | None,
        phone: str | None,
        access_token: str | None = None,
    ) -> FamilyMemberResponse: ...

    def delete_family_member(
        self, member_id: str, resident_id: str, access_token: str | None = None
    ) -> bool: ...

    def list_community_notices(
        self, access_token: str | None = None
    ) -> list[CommunityNoticeResponse]: ...

    def create_community_notice(
        self,
        title: str,
        content: str,
        category: NoticeCategory,
        pinned: bool,
        published_by: str,
        access_token: str | None = None,
    ) -> CommunityNoticeResponse: ...

    def list_community_events(
        self, access_token: str | None = None
    ) -> list[CommunityEventResponse]: ...

    def create_community_event(
        self,
        title: str,
        description: str,
        location: str,
        event_date: datetime,
        organizer: str,
        access_token: str | None = None,
    ) -> CommunityEventResponse: ...

    def list_community_contacts(
        self, access_token: str | None = None
    ) -> list[CommunityContactResponse]: ...

    def create_community_contact(
        self,
        name: str,
        role_title: str,
        department: str,
        phone: str,
        email: str | None,
        availability: str,
        is_emergency: bool,
        access_token: str | None = None,
    ) -> CommunityContactResponse: ...

    def list_visitor_gate_logs(
        self, limit: int = 30, access_token: str | None = None
    ) -> list[VisitorEntryLogResponse]: ...

    def list_admin_ids(self, access_token: str | None = None) -> list[str]: ...

    def create_delivery(
        self,
        apartment_id: str,
        resident_name: str | None,
        delivery_type: DeliveryType,
        vendor_or_carrier: str,
        courier_name: str,
        courier_mobile: str | None,
        tracking_reference: str | None,
        notes: str | None,
        recorded_by: str,
        access_token: str | None = None,
    ) -> DeliveryResponse: ...

    def list_deliveries(
        self,
        apartment_ids: list[str] | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[DeliveryResponse]: ...

    def get_delivery_by_id(
        self, delivery_id: str, access_token: str | None = None
    ) -> DeliveryResponse | None: ...

    def update_delivery_status(
        self, delivery_id: str, new_status: DeliveryStatus, access_token: str | None = None
    ) -> DeliveryResponse | None: ...

    def create_security_alert(
        self,
        title: str,
        description: str,
        alert_type: AlertType,
        severity: AlertSeverity,
        location: str,
        reported_by: str,
        access_token: str | None = None,
    ) -> SecurityAlertResponse: ...

    def list_security_alerts(
        self, limit: int = 50, access_token: str | None = None
    ) -> list[SecurityAlertResponse]: ...

    def get_security_alert_by_id(
        self, alert_id: str, access_token: str | None = None
    ) -> SecurityAlertResponse | None: ...

    def update_security_alert_status(
        self,
        alert_id: str,
        new_status: AlertStatus,
        resolved_by: str | None,
        access_token: str | None = None,
    ) -> SecurityAlertResponse | None: ...

    def list_resident_ids(self, access_token: str | None = None) -> list[str]: ...

    def list_grocery_categories(
        self, access_token: str | None = None
    ) -> list[GroceryCategoryResponse]: ...

    def get_grocery_category_by_id(
        self, category_id: str, access_token: str | None = None
    ) -> GroceryCategoryResponse | None: ...

    def list_grocery_products(
        self,
        category_id: str | None = None,
        include_inactive: bool = False,
        access_token: str | None = None,
    ) -> list[GroceryProductResponse]: ...

    def get_grocery_product_by_id(
        self, product_id: str, access_token: str | None = None
    ) -> GroceryProductResponse | None: ...

    def create_grocery_product(
        self, payload: GroceryProductCreate, access_token: str | None = None
    ) -> GroceryProductResponse: ...

    def update_grocery_product(
        self, product_id: str, payload: GroceryProductUpdate, access_token: str | None = None
    ) -> GroceryProductResponse | None: ...

    def list_cart_items(
        self, resident_id: str, access_token: str | None = None
    ) -> list[CartItemResponse]: ...

    def upsert_cart_item(
        self, resident_id: str, product_id: str, quantity: float, access_token: str | None = None
    ) -> CartItemResponse: ...

    def remove_cart_item(
        self, resident_id: str, product_id: str, access_token: str | None = None
    ) -> bool: ...

    def clear_cart(self, resident_id: str, access_token: str | None = None) -> None: ...

    def create_grocery_order(
        self,
        resident_id: str,
        apartment_id: str,
        fulfillment_type: FulfillmentType,
        subtotal: float,
        delivery_charge: float,
        total_price: float,
        notes: str | None,
        items: list[dict[str, Any]],
        access_token: str | None = None,
    ) -> GroceryOrderResponse: ...

    def list_grocery_orders(
        self, resident_id: str | None = None, access_token: str | None = None
    ) -> list[GroceryOrderResponse]: ...

    def get_grocery_order_by_id(
        self, order_id: str, access_token: str | None = None
    ) -> GroceryOrderResponse | None: ...

    def update_grocery_order_status(
        self,
        order_id: str,
        new_status: MarketplaceOrderStatus,
        access_token: str | None = None,
    ) -> GroceryOrderResponse | None: ...

    def adjust_product_stock(
        self, product_id: str, delta: float, access_token: str | None = None
    ) -> None: ...

    def create_group_campaign(
        self,
        product_id: str,
        title: str,
        target_quantity: float,
        unit: str,
        unit_price: float,
        bulk_unit_price: float,
        expires_in_hours: int,
        recommended_by_ai: bool,
        ai_rationale: str | None,
        product_name: str,
        access_token: str | None = None,
    ) -> GroupCampaignResponse: ...

    def list_group_campaigns(
        self, access_token: str | None = None
    ) -> list[GroupCampaignResponse]: ...

    def get_group_campaign_by_id(
        self, campaign_id: str, access_token: str | None = None
    ) -> GroupCampaignResponse | None: ...

    def join_group_campaign(
        self,
        campaign_id: str,
        resident_id: str,
        quantity: float,
        estimated_cost: float,
        new_status: CampaignStatus,
        access_token: str | None = None,
    ) -> GroupCampaignResponse: ...

    def approve_group_campaign(
        self,
        campaign_id: str,
        approved_by: str,
        access_token: str | None = None,
    ) -> GroupCampaignResponse | None: ...

    def update_group_campaign_status(
        self,
        campaign_id: str,
        new_status: CampaignStatus,
        access_token: str | None = None,
    ) -> GroupCampaignResponse | None: ...


class SupabaseRepository:
    """Supabase PostgREST implementation of DataRepository."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _client(self, access_token: str | None = None):
        if not self._settings.supabase_configured:
            raise ApiError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase is not configured on the server.",
                error_code="SUPABASE_NOT_CONFIGURED",
            )
        return create_server_supabase_client(self._settings, access_token)

    def get_user_profile(
        self,
        user_id: str,
        email: str | None,
        access_token: str | None = None,
        email_verified: bool | None = None,
    ) -> CurrentUserResponse | None:
        client = self._client(access_token)
        try:
            profile_res = (
                client.table("profiles")
                .select(
                    "id, email, role, status, email_verified, profile_completed, "
                    "invited_role, status_reason, display_name, phone, avatar_url, created_at"
                )
                .eq("id", user_id)
                .limit(1)
                .execute()
            )
        except Exception as exc:
            if "42703" not in str(exc) and "does not exist" not in str(exc):
                raise
            profile_res = (
                client.table("profiles")
                .select("id, role, display_name, phone, created_at")
                .eq("id", user_id)
                .limit(1)
                .execute()
            )
        rows = profile_res.data or []
        if not rows:
            return None
        profile = rows[0]

        if email_verified is True and profile.get("email_verified") is False:
            try:
                sync_updates: dict[str, Any] = {"email_verified": True}
                if email and not profile.get("email"):
                    sync_updates["email"] = email
                client.table("profiles").update(sync_updates).eq("id", user_id).execute()
                profile["email_verified"] = True
                if email and not profile.get("email"):
                    profile["email"] = email
            except Exception:
                pass

        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            ra_res = (
                client.table("resident_apartments")
                .select(
                    "relationship, active_from, active_to, apartments(id, block, unit_number, floor_number, status)"
                )
                .eq("resident_id", user_id)
                .lte("active_from", now_iso)
                .execute()
            )
        except Exception as exc:
            if "42703" not in str(exc) and "does not exist" not in str(exc):
                raise
            ra_res = (
                client.table("resident_apartments")
                .select(
                    "relationship, active_from, active_to, apartments(id, block, unit_number, status)"
                )
                .eq("resident_id", user_id)
                .lte("active_from", now_iso)
                .execute()
            )

        apartments: list[ApartmentSummary] = []
        for membership in ra_res.data or []:
            active_to = membership.get("active_to")
            if active_to and str(active_to) <= now_iso:
                continue
            apt = membership.get("apartments")
            if isinstance(apt, list):
                apt = apt[0] if apt else None
            if not apt:
                continue
            apartments.append(
                ApartmentSummary(
                    id=str(apt["id"]),
                    block=apt["block"],
                    unit_number=apt["unit_number"],
                    floor_number=(
                        int(apt["floor_number"])
                        if apt.get("floor_number") is not None
                        else None
                    ),
                    status=apt["status"],
                    relationship=membership["relationship"],
                )
            )

        resolved_role = UserRole(profile["role"])
        skills: list[str] = []
        if resolved_role == UserRole.MAINTENANCE:
            try:
                tech_res = (
                    client.table("technicians")
                    .select("skills")
                    .eq("profile_id", user_id)
                    .limit(1)
                    .execute()
                )
                if tech_res.data:
                    skills = list(tech_res.data[0].get("skills") or [])
            except Exception:
                skills = []

        resolved_email = email or profile.get("email")
        resolved_verified = (
            bool(email_verified)
            if email_verified is not None
            else bool(profile.get("email_verified", True))
        )
        if email_verified is False and profile.get("email_verified") is True:
            resolved_verified = True

        return CurrentUserResponse(
            id=str(profile["id"]),
            email=resolved_email,
            role=resolved_role,
            status=AccountStatus(profile.get("status") or AccountStatus.ACTIVE.value),
            email_verified=resolved_verified,
            profile_completed=bool(profile.get("profile_completed", True)),
            invited_role=(
                UserRole(profile["invited_role"])
                if profile.get("invited_role")
                else None
            ),
            status_reason=profile.get("status_reason"),
            skills=skills,
            display_name=profile["display_name"],
            phone=profile.get("phone"),
            avatar_url=profile.get("avatar_url"),
            created_at=profile["created_at"],
            apartments=apartments,
        )

    def ensure_resident_profile(
        self,
        user_id: str,
        email: str | None,
        display_name: str | None = None,
        avatar_url: str | None = None,
        access_token: str | None = None,
        email_verified: bool = True,
    ) -> CurrentUserResponse | None:
        existing = self.get_user_profile(
            user_id, email, access_token, email_verified=email_verified
        )
        if existing is not None:
            return existing

        client = self._client(access_token)
        invited_role: UserRole | None = None
        invited_by: str | None = None
        invite_id: str | None = None
        invite_skills: list[str] = []
        invite_name: str | None = None

        if email and email.strip():
            now_iso = datetime.now(timezone.utc).isoformat()
            try:
                inv_res = (
                    client.table("staff_invitations")
                    .select("id, invited_role, invited_by, display_name, skills, expires_at")
                    .ilike("email", email.strip())
                    .eq("status", "invited")
                    .gt("expires_at", now_iso)
                    .order("created_at", desc=True)
                    .limit(1)
                    .execute()
                )
                if inv_res.data:
                    inv = inv_res.data[0]
                    invite_id = str(inv["id"])
                    invited_role = UserRole(inv["invited_role"])
                    invited_by = str(inv["invited_by"]) if inv.get("invited_by") else None
                    invite_skills = list(inv.get("skills") or [])
                    invite_name = inv.get("display_name")
            except Exception:
                pass

        resolved_name = (
            (display_name or "").strip()[:100]
            or (invite_name or "").strip()[:100]
            or (email.split("@")[0].strip()[:100] if email and "@" in email else "")
            or "Nestly User"
        )
        target_role = invited_role or UserRole.RESIDENT
        target_status = (
            AccountStatus.PENDING if invited_role is not None else AccountStatus.ACTIVE
        )
        profile_completed = invited_role is None

        row: dict[str, Any] = {
            "id": user_id,
            "email": email,
            "role": target_role.value,
            "status": target_status.value,
            "email_verified": bool(email_verified),
            "profile_completed": profile_completed,
            "invited_by": invited_by,
            "invited_role": invited_role.value if invited_role else None,
            "display_name": resolved_name,
        }
        if avatar_url and avatar_url.strip():
            row["avatar_url"] = avatar_url.strip()

        try:
            client.table("profiles").upsert(
                row,
                on_conflict="id",
                ignore_duplicates=True,
            ).execute()
        except Exception as exc:
            if "42703" not in str(exc) and "does not exist" not in str(exc):
                raise
            client.table("profiles").upsert(
                {
                    "id": user_id,
                    "role": UserRole.RESIDENT.value,
                    "display_name": resolved_name,
                },
                on_conflict="id",
                ignore_duplicates=True,
            ).execute()

        if invite_id:
            try:
                client.table("staff_invitations").update({"status": "registered"}).eq(
                    "id", invite_id
                ).execute()
            except Exception:
                pass
            if target_role == UserRole.MAINTENANCE:
                try:
                    client.table("technicians").upsert(
                        {
                            "profile_id": user_id,
                            "skills": invite_skills,
                            "availability_status": "available",
                            "active": False,
                        },
                        on_conflict="profile_id",
                    ).execute()
                except Exception:
                    pass

        return self.get_user_profile(
            user_id, email, access_token, email_verified=email_verified
        )

    def update_user_profile(
        self,
        user_id: str,
        email: str | None,
        display_name: str | None,
        phone: str | None,
        avatar_url: str | None = None,
        skills: list[str] | None = None,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        current = self.get_user_profile(user_id, email, access_token)
        if current is None:
            return None

        client = self._client(access_token)
        updates: dict[str, Any] = {}
        if display_name is not None:
            updates["display_name"] = display_name.strip()
        if phone is not None:
            updates["phone"] = phone.strip() or None
        if avatar_url is not None:
            updates["avatar_url"] = avatar_url.strip() or None

        final_name = str(updates.get("display_name", current.display_name)).strip()
        final_phone = (
            updates["phone"] if "phone" in updates else current.phone
        )
        if len(final_name) >= 2 and bool((final_phone or "").strip()):
            updates["profile_completed"] = True

        if updates:
            try:
                client.table("profiles").update(updates).eq("id", user_id).execute()
            except Exception as exc:
                if "42703" not in str(exc) and "does not exist" not in str(exc):
                    raise
                updates.pop("profile_completed", None)
                if updates:
                    client.table("profiles").update(updates).eq("id", user_id).execute()

        if current.role == UserRole.MAINTENANCE and skills is not None:
            clean_skills = [s.strip().lower() for s in skills if s.strip()]
            client.table("technicians").upsert(
                {
                    "profile_id": user_id,
                    "skills": clean_skills,
                    "availability_status": "available",
                    "active": current.status == AccountStatus.ACTIVE,
                },
                on_conflict="profile_id",
            ).execute()

        return self.get_user_profile(user_id, email, access_token)

    def _map_profile_list(
        self, client: Any, rows: list[dict[str, Any]]
    ) -> list[CurrentUserResponse]:
        now_iso = datetime.now(timezone.utc).isoformat()
        ra_res = (
            client.table("resident_apartments")
            .select(
                "resident_id, relationship, active_from, active_to, apartments(id, block, unit_number, floor_number, status)"
            )
            .lte("active_from", now_iso)
            .execute()
        )
        apts_by_user: dict[str, list[ApartmentSummary]] = {}
        for membership in ra_res.data or []:
            active_to = membership.get("active_to")
            if active_to and str(active_to) <= now_iso:
                continue
            apt = membership.get("apartments")
            if isinstance(apt, list):
                apt = apt[0] if apt else None
            if not apt:
                continue
            rid = str(membership["resident_id"])
            apts_by_user.setdefault(rid, []).append(
                ApartmentSummary(
                    id=str(apt["id"]),
                    block=apt["block"],
                    unit_number=apt["unit_number"],
                    floor_number=(
                        int(apt["floor_number"])
                        if apt.get("floor_number") is not None
                        else None
                    ),
                    status=apt["status"],
                    relationship=membership["relationship"],
                )
            )

        skills_by_profile: dict[str, list[str]] = {}
        try:
            tech_res = client.table("technicians").select("profile_id, skills").execute()
            for tr in tech_res.data or []:
                skills_by_profile[str(tr["profile_id"])] = list(tr.get("skills") or [])
        except Exception:
            pass

        return [
            CurrentUserResponse(
                id=str(row["id"]),
                email=row.get("email"),
                role=UserRole(row["role"]),
                status=AccountStatus(row.get("status") or AccountStatus.ACTIVE.value),
                email_verified=bool(row.get("email_verified", True)),
                profile_completed=bool(row.get("profile_completed", True)),
                invited_role=(
                    UserRole(row["invited_role"])
                    if row.get("invited_role")
                    else None
                ),
                status_reason=row.get("status_reason"),
                skills=skills_by_profile.get(str(row["id"]), []),
                display_name=row["display_name"],
                phone=row.get("phone"),
                avatar_url=row.get("avatar_url"),
                created_at=row["created_at"],
                apartments=apts_by_user.get(str(row["id"]), []),
            )
            for row in rows
        ]

    def list_all_users(
        self, access_token: str | None = None
    ) -> list[CurrentUserResponse]:
        client = self._client(access_token)
        res = (
            client.table("profiles")
            .select(
                "id, email, role, status, email_verified, profile_completed, "
                "invited_role, status_reason, display_name, phone, avatar_url, created_at"
            )
            .order("created_at", desc=True)
            .execute()
        )
        return self._map_profile_list(client, res.data or [])

    def list_staff_invitations(
        self, access_token: str | None = None
    ) -> list[StaffInviteResponse]:
        client = self._client(access_token)
        res = (
            client.table("staff_invitations")
            .select(
                "id, email, invited_role, display_name, skills, invited_by, status, expires_at, created_at"
            )
            .order("created_at", desc=True)
            .execute()
        )
        return [
            StaffInviteResponse(
                id=str(row["id"]),
                email=row["email"],
                invited_role=UserRole(row["invited_role"]),
                display_name=row.get("display_name"),
                skills=list(row.get("skills") or []),
                invited_by=str(row["invited_by"]) if row.get("invited_by") else None,
                status=row["status"],
                email_sent=False,
                expires_at=row["expires_at"],
                created_at=row["created_at"],
            )
            for row in (res.data or [])
        ]

    def create_staff_invitation(
        self,
        email: str,
        role: UserRole,
        invited_by: str,
        display_name: str | None = None,
        skills: list[str] | None = None,
        redirect_url: str | None = None,
        access_token: str | None = None,
    ) -> StaffInviteResponse:
        normalized_email = email.strip().lower()
        client = self._client(access_token)
        existing_prof = (
            client.table("profiles")
            .select("id")
            .ilike("email", normalized_email)
            .limit(1)
            .execute()
        )
        if existing_prof.data:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists. Update their role or status in the Users table.",
                error_code="USER_ALREADY_EXISTS",
            )

        clean_skills = [s.strip().lower() for s in (skills or []) if s.strip()]
        # Revoke any previous open invite for the same email
        client.table("staff_invitations").update({"status": "revoked"}).ilike(
            "email", normalized_email
        ).eq("status", "invited").execute()

        inv_res = (
            client.table("staff_invitations")
            .insert(
                {
                    "email": normalized_email,
                    "invited_role": role.value,
                    "display_name": display_name.strip() if display_name else None,
                    "skills": clean_skills,
                    "invited_by": invited_by,
                    "status": "invited",
                }
            )
            .execute()
        )
        row = (inv_res.data or [])[0]

        email_sent = False
        note: str | None = None
        if _has_service_role_key(self._settings):
            target_redirect = (
                (redirect_url or "").strip()
                or (
                    self._settings.cors_origin_list[0]
                    if self._settings.cors_origin_list
                    else "http://localhost:5173"
                )
            )
            try:
                client.auth.admin.invite_user_by_email(
                    normalized_email,
                    {
                        "redirect_to": target_redirect,
                        "data": {
                            "invited_role": role.value,
                            "display_name": (display_name or normalized_email.split("@")[0]).strip(),
                        },
                    },
                )
                email_sent = True
                note = "Supabase invite email dispatched. Staff member can accept, complete profile, and await approval."
            except Exception as exc:
                note = (
                    f"Invitation recorded ({role.value}), but Supabase email dispatch was skipped: {exc}. "
                    "The invited staff member can register on the login page with this exact email and verify their email."
                )
        else:
            note = "Invitation recorded. Staff member can register on the login page with this exact email."

        return StaffInviteResponse(
            id=str(row["id"]),
            email=row["email"],
            invited_role=UserRole(row["invited_role"]),
            display_name=row.get("display_name"),
            skills=list(row.get("skills") or []),
            invited_by=str(row["invited_by"]) if row.get("invited_by") else None,
            status=row["status"],
            email_sent=email_sent,
            note=note,
            expires_at=row["expires_at"],
            created_at=row["created_at"],
        )

    def revoke_staff_invitation(
        self, invitation_id: str, access_token: str | None = None
    ) -> bool:
        client = self._client(access_token)
        res = (
            client.table("staff_invitations")
            .update({"status": "revoked"})
            .eq("id", invitation_id)
            .execute()
        )
        return bool(res.data)

    def update_user_status(
        self,
        user_id: str,
        new_status: AccountStatus,
        reason: str | None,
        reviewed_by: str,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        client = self._client(access_token)
        existing = self.get_user_profile(user_id, None, access_token)
        if existing is None:
            return None

        now_iso = datetime.now(timezone.utc).isoformat()
        client.table("profiles").update(
            {
                "status": new_status.value,
                "status_reason": reason.strip() if reason and reason.strip() else None,
                "reviewed_by": reviewed_by,
                "reviewed_at": now_iso,
            }
        ).eq("id", user_id).execute()

        if existing.role == UserRole.MAINTENANCE:
            client.table("technicians").upsert(
                {
                    "profile_id": user_id,
                    "skills": existing.skills,
                    "availability_status": "available",
                    "active": new_status == AccountStatus.ACTIVE,
                },
                on_conflict="profile_id",
            ).execute()

        return self.get_user_profile(user_id, existing.email, access_token)

    def update_user_role(
        self,
        user_id: str,
        new_role: UserRole,
        skills: list[str] | None,
        reviewed_by: str,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        client = self._client(access_token)
        existing = self.get_user_profile(user_id, None, access_token)
        if existing is None:
            return None

        now_iso = datetime.now(timezone.utc).isoformat()
        client.table("profiles").update(
            {
                "role": new_role.value,
                "reviewed_by": reviewed_by,
                "reviewed_at": now_iso,
            }
        ).eq("id", user_id).execute()

        if new_role == UserRole.MAINTENANCE:
            clean_skills = (
                [s.strip().lower() for s in skills if s.strip()]
                if skills is not None
                else existing.skills
            )
            client.table("technicians").upsert(
                {
                    "profile_id": user_id,
                    "skills": clean_skills,
                    "availability_status": "available",
                    "active": existing.status == AccountStatus.ACTIVE,
                },
                on_conflict="profile_id",
            ).execute()
        elif existing.role == UserRole.MAINTENANCE:
            client.table("technicians").update({"active": False}).eq(
                "profile_id", user_id
            ).execute()

        return self.get_user_profile(user_id, existing.email, access_token)

    def list_apartments(
        self, resident_id: str | None = None, access_token: str | None = None
    ) -> list[ApartmentRecord]:
        client = self._client(access_token)
        if resident_id is None:
            try:
                res = (
                    client.table("apartments")
                    .select("id, block, unit_number, floor_number, status")
                    .order("block")
                    .order("unit_number")
                    .execute()
                )
            except Exception as exc:
                if "42703" not in str(exc) and "does not exist" not in str(exc):
                    raise
                res = (
                    client.table("apartments")
                    .select("id, block, unit_number, status")
                    .order("block")
                    .order("unit_number")
                    .execute()
                )
            return [map_apartment(r) for r in (res.data or [])]

        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            ra_res = (
                client.table("resident_apartments")
                .select("active_to, apartments(id, block, unit_number, floor_number, status)")
                .eq("resident_id", resident_id)
                .lte("active_from", now_iso)
                .execute()
            )
        except Exception as exc:
            if "42703" not in str(exc) and "does not exist" not in str(exc):
                raise
            ra_res = (
                client.table("resident_apartments")
                .select("active_to, apartments(id, block, unit_number, status)")
                .eq("resident_id", resident_id)
                .lte("active_from", now_iso)
                .execute()
            )
        items: list[ApartmentRecord] = []
        for row in ra_res.data or []:
            if row.get("active_to") and str(row["active_to"]) <= now_iso:
                continue
            apt = row.get("apartments")
            if isinstance(apt, list):
                apt = apt[0] if apt else None
            if apt:
                items.append(map_apartment(apt))
        return items

    def list_available_apartments(
        self, access_token: str | None = None
    ) -> list[ApartmentRecord]:
        client = self._client(access_token)
        all_apts = self.list_apartments(resident_id=None, access_token=access_token)
        now_iso = datetime.now(timezone.utc).isoformat()
        ra_res = (
            client.table("resident_apartments")
            .select("apartment_id, active_to")
            .lte("active_from", now_iso)
            .execute()
        )
        occupied_ids = {
            str(row["apartment_id"])
            for row in (ra_res.data or [])
            if not row.get("active_to") or str(row["active_to"]) > now_iso
        }
        return [
            apt
            for apt in all_apts
            if apt.id not in occupied_ids and apt.status != "maintenance"
        ]

    def list_residents(
        self, access_token: str | None = None
    ) -> list[CurrentUserResponse]:
        client = self._client(access_token)
        prof_res = (
            client.table("profiles")
            .select("id, role, display_name, phone, avatar_url, created_at")
            .eq("role", UserRole.RESIDENT.value)
            .order("created_at", desc=True)
            .execute()
        )
        now_iso = datetime.now(timezone.utc).isoformat()
        ra_res = (
            client.table("resident_apartments")
            .select(
                "resident_id, relationship, active_from, active_to, apartments(id, block, unit_number, floor_number, status)"
            )
            .lte("active_from", now_iso)
            .execute()
        )
        apts_by_resident: dict[str, list[ApartmentSummary]] = {}
        for membership in ra_res.data or []:
            active_to = membership.get("active_to")
            if active_to and str(active_to) <= now_iso:
                continue
            apt = membership.get("apartments")
            if isinstance(apt, list):
                apt = apt[0] if apt else None
            if not apt:
                continue
            rid = str(membership["resident_id"])
            apts_by_resident.setdefault(rid, []).append(
                ApartmentSummary(
                    id=str(apt["id"]),
                    block=apt["block"],
                    unit_number=apt["unit_number"],
                    floor_number=(
                        int(apt["floor_number"])
                        if apt.get("floor_number") is not None
                        else None
                    ),
                    status=apt["status"],
                    relationship=membership["relationship"],
                )
            )

        return [
            CurrentUserResponse(
                id=str(row["id"]),
                email=None,
                role=UserRole(row["role"]),
                display_name=row["display_name"],
                phone=row.get("phone"),
                avatar_url=row.get("avatar_url"),
                created_at=row["created_at"],
                apartments=apts_by_resident.get(str(row["id"]), []),
            )
            for row in (prof_res.data or [])
        ]

    def link_resident_apartment(
        self,
        user_id: str,
        email: str | None,
        apartment_id: str,
        relationship: str,
        require_unassigned: bool = True,
        access_token: str | None = None,
    ) -> CurrentUserResponse:
        client = self._client(access_token)
        apt_res = (
            client.table("apartments")
            .select("id, status")
            .eq("id", apartment_id)
            .limit(1)
            .execute()
        )
        apt_rows = apt_res.data or []
        if not apt_rows:
            raise ApiError(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected apartment unit was not found.",
                error_code="APARTMENT_NOT_FOUND",
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        active_res = (
            client.table("resident_apartments")
            .select("id, resident_id, active_to")
            .eq("apartment_id", apartment_id)
            .lte("active_from", now_iso)
            .execute()
        )
        active_links = [
            row
            for row in (active_res.data or [])
            if not row.get("active_to") or str(row["active_to"]) > now_iso
        ]

        if any(str(row["resident_id"]) == user_id for row in active_links):
            profile = self.get_user_profile(user_id, email, access_token)
            if profile is None:
                raise ApiError(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User profile not found.",
                    error_code="PROFILE_NOT_FOUND",
                )
            return profile

        if require_unassigned and active_links:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail="This apartment is already assigned to another resident. Ask a community admin to add you to the unit.",
                error_code="APARTMENT_ALREADY_OCCUPIED",
            )

        client.table("resident_apartments").insert(
            {
                "resident_id": user_id,
                "apartment_id": apartment_id,
                "relationship": relationship,
            }
        ).execute()

        if apt_rows[0].get("status") == "vacant":
            client.table("apartments").update({"status": "occupied"}).eq(
                "id", apartment_id
            ).execute()

        profile = self.get_user_profile(user_id, email, access_token)
        if profile is None:
            raise ApiError(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User profile not found.",
                error_code="PROFILE_NOT_FOUND",
            )
        return profile

    def is_active_resident_of(
        self,
        user_id: str,
        apartment_id: str,
        access_token: str | None = None,
    ) -> bool:
        client = self._client(access_token)
        now_iso = datetime.now(timezone.utc).isoformat()
        res = (
            client.table("resident_apartments")
            .select("id, active_to")
            .eq("resident_id", user_id)
            .eq("apartment_id", apartment_id)
            .lte("active_from", now_iso)
            .execute()
        )
        for row in res.data or []:
            active_to = row.get("active_to")
            if not active_to or str(active_to) > now_iso:
                return True
        return False

    def create_complaint(
        self,
        resident_id: str,
        apartment_id: str,
        category: ComplaintCategory,
        description: str,
        priority: ComplaintPriority,
        image_urls: list[str] | None = None,
        access_token: str | None = None,
    ) -> ComplaintResponse:
        client = self._client(access_token)
        insert_res = (
            client.table("complaints")
            .insert(
                {
                    "resident_id": resident_id,
                    "apartment_id": apartment_id,
                    "category": category.value,
                    "description": description,
                    "priority": priority.value,
                    "status": ComplaintStatus.SUBMITTED.value,
                    "image_urls": image_urls or [],
                }
            )
            .execute()
        )
        if not insert_res.data:
            raise ApiError(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to persist complaint record.",
                error_code="COMPLAINT_CREATE_FAILED",
            )
        created_id = str(insert_res.data[0]["id"])
        return self.get_complaint_by_id(created_id, access_token) or map_complaint(
            insert_res.data[0]
        )

    def list_complaints(
        self,
        resident_id: str | None,
        complaint_status: ComplaintStatus | None,
        category: ComplaintCategory | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[ComplaintResponse], int]:
        client = self._client(access_token)
        query = client.table("complaints").select(COMPLAINT_SELECT, count="exact")
        if resident_id is not None:
            query = query.eq("resident_id", resident_id)
        if complaint_status is not None:
            query = query.eq("status", complaint_status.value)
        if category is not None:
            query = query.eq("category", category.value)

        res = (
            query.order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        items = [map_complaint(row) for row in (res.data or [])]
        return items, (res.count if res.count is not None else len(items))

    def get_complaint_by_id(
        self, complaint_id: str, access_token: str | None = None
    ) -> ComplaintResponse | None:
        res = (
            self._client(access_token)
            .table("complaints")
            .select(COMPLAINT_SELECT)
            .eq("id", complaint_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_complaint(rows[0]) if rows else None

    def update_complaint(
        self,
        complaint_id: str,
        complaint_status: ComplaintStatus | None,
        priority: ComplaintPriority | None,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        updates: dict[str, Any] = {}
        if complaint_status is not None:
            updates["status"] = complaint_status.value
        if priority is not None:
            updates["priority"] = priority.value
        if updates:
            self._client(access_token).table("complaints").update(updates).eq(
                "id", complaint_id
            ).execute()
        return self.get_complaint_by_id(complaint_id, access_token)

    def list_technicians(
        self, access_token: str | None = None
    ) -> list[TechnicianResponse]:
        res = (
            self._client(access_token)
            .table("technicians")
            .select("id, profile_id, skills, availability_status, active, profiles(display_name)")
            .eq("active", True)
            .execute()
        )
        return [map_technician(r) for r in (res.data or [])]

    def get_technician_by_id(
        self, technician_id: str, access_token: str | None = None
    ) -> TechnicianResponse | None:
        res = (
            self._client(access_token)
            .table("technicians")
            .select("id, profile_id, skills, availability_status, active, profiles(display_name)")
            .eq("id", technician_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_technician(rows[0]) if rows else None

    def get_technician_by_profile_id(
        self, profile_id: str, access_token: str | None = None
    ) -> TechnicianResponse | None:
        res = (
            self._client(access_token)
            .table("technicians")
            .select("id, profile_id, skills, availability_status, active, profiles(display_name)")
            .eq("profile_id", profile_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_technician(rows[0]) if rows else None

    def create_work_order(
        self,
        complaint_id: str,
        technician_id: str,
        assigned_by: str,
        access_token: str | None = None,
    ) -> WorkOrderResponse:
        client = self._client(access_token)
        try:
            res = (
                client.table("work_orders")
                .insert(
                    {
                        "complaint_id": complaint_id,
                        "technician_id": technician_id,
                        "assigned_by": assigned_by,
                        "status": WorkOrderStatus.ASSIGNED.value,
                    }
                )
                .execute()
            )
        except Exception as exc:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active work order already exists for this complaint.",
                error_code="DUPLICATE_WORK_ORDER",
            ) from exc

        if not res.data:
            raise ApiError(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create work order.",
                error_code="WORK_ORDER_CREATE_FAILED",
            )

        client.table("complaints").update({"status": ComplaintStatus.ASSIGNED.value}).eq(
            "id", complaint_id
        ).execute()
        wo_id = str(res.data[0]["id"])
        return self.get_work_order_by_id(wo_id, access_token) or map_work_order(res.data[0])

    def list_work_orders(
        self,
        technician_id: str | None,
        work_status: WorkOrderStatus | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[WorkOrderResponse], int]:
        query = self._client(access_token).table("work_orders").select(
            WORK_ORDER_SELECT, count="exact"
        )
        if technician_id is not None:
            query = query.eq("technician_id", technician_id)
        if work_status is not None:
            query = query.eq("status", work_status.value)
        res = (
            query.order("assigned_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        items = [map_work_order(r) for r in (res.data or [])]
        return items, (res.count if res.count is not None else len(items))

    def get_work_order_by_id(
        self, work_order_id: str, access_token: str | None = None
    ) -> WorkOrderResponse | None:
        res = (
            self._client(access_token)
            .table("work_orders")
            .select(WORK_ORDER_SELECT)
            .eq("id", work_order_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_work_order(rows[0]) if rows else None

    def update_work_order_status(
        self,
        work_order_id: str,
        new_status: WorkOrderStatus,
        resolution_note: str | None,
        access_token: str | None = None,
    ) -> WorkOrderResponse | None:
        client = self._client(access_token)
        updates: dict[str, Any] = {"status": new_status.value}
        if resolution_note is not None:
            updates["resolution_note"] = resolution_note
        if new_status in (WorkOrderStatus.RESOLVED, WorkOrderStatus.CLOSED):
            updates["resolved_at"] = datetime.now(timezone.utc).isoformat()

        res = client.table("work_orders").update(updates).eq("id", work_order_id).execute()
        if not res.data:
            return None
        complaint_id = str(res.data[0]["complaint_id"])
        complaint_status_map = {
            WorkOrderStatus.IN_PROGRESS: ComplaintStatus.IN_PROGRESS.value,
            WorkOrderStatus.RESOLVED: ComplaintStatus.RESOLVED.value,
            WorkOrderStatus.CLOSED: ComplaintStatus.CLOSED.value,
        }
        if new_status in complaint_status_map:
            client.table("complaints").update(
                {"status": complaint_status_map[new_status]}
            ).eq("id", complaint_id).execute()
        return self.get_work_order_by_id(work_order_id, access_token)

    def create_visitor(
        self,
        host_apartment_id: str,
        visitor_name: str,
        purpose: str,
        expected_at: datetime,
        expiry_at: datetime,
        created_by: str,
        mobile_number: str | None = None,
        visitor_category: VisitorCategory = VisitorCategory.GUEST,
        resident_name: str | None = None,
        vehicle_number: str | None = None,
        photo_url: str | None = None,
        entry_reference: str | None = None,
        access_token: str | None = None,
    ) -> VisitorResponse:
        res = (
            self._client(access_token)
            .table("visitors")
            .insert(
                {
                    "host_apartment_id": host_apartment_id,
                    "visitor_name": visitor_name,
                    "mobile_number": mobile_number,
                    "visitor_category": visitor_category.value,
                    "resident_name": resident_name,
                    "purpose": purpose,
                    "vehicle_number": vehicle_number,
                    "photo_url": photo_url,
                    "entry_reference": entry_reference,
                    "expected_at": expected_at.isoformat(),
                    "expiry_at": expiry_at.isoformat(),
                    "status": VisitorStatus.PENDING.value,
                    "created_by": created_by,
                }
            )
            .execute()
        )
        if not res.data:
            raise ApiError(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to register visitor.",
                error_code="VISITOR_CREATE_FAILED",
            )
        vid = str(res.data[0]["id"])
        return self.get_visitor_by_id(vid, access_token) or map_visitor(res.data[0])

    def list_visitors(
        self,
        host_apartment_ids: list[str] | None,
        visitor_status: VisitorStatus | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[VisitorResponse], int]:
        if host_apartment_ids is not None and len(host_apartment_ids) == 0:
            return [], 0
        query = self._client(access_token).table("visitors").select(
            VISITOR_SELECT, count="exact"
        )
        if host_apartment_ids is not None:
            query = query.in_("host_apartment_id", host_apartment_ids)
        if visitor_status is not None:
            query = query.eq("status", visitor_status.value)
        res = (
            query.order("expected_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        items = [map_visitor(r) for r in (res.data or [])]
        return items, (res.count if res.count is not None else len(items))

    def get_visitor_by_id(
        self, visitor_id: str, access_token: str | None = None
    ) -> VisitorResponse | None:
        res = (
            self._client(access_token)
            .table("visitors")
            .select(VISITOR_SELECT)
            .eq("id", visitor_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_visitor(rows[0]) if rows else None

    def record_visitor_approval(
        self,
        visitor_id: str,
        resident_id: str,
        decision: ApprovalDecision,
        expires_at: datetime,
        note: str | None,
        access_token: str | None = None,
    ) -> VisitorResponse:
        client = self._client(access_token)
        client.table("visitor_approvals").insert(
            {
                "visitor_id": visitor_id,
                "resident_id": resident_id,
                "decision": decision.value,
                "expires_at": expires_at.isoformat(),
                "note": note,
            }
        ).execute()
        new_status = (
            VisitorStatus.APPROVED.value
            if decision == ApprovalDecision.APPROVED
            else VisitorStatus.REJECTED.value
        )
        client.table("visitors").update({"status": new_status}).eq("id", visitor_id).execute()
        updated = self.get_visitor_by_id(visitor_id, access_token)
        if not updated:
            raise ApiError(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Visitor not found.",
                error_code="VISITOR_NOT_FOUND",
            )
        return updated

    def record_visitor_gate_event(
        self,
        visitor_id: str,
        guard_profile_id: str,
        event_type: str,
        new_visitor_status: VisitorStatus,
        access_token: str | None = None,
    ) -> VisitorEntryLogResponse:
        client = self._client(access_token)
        now_iso = datetime.now(timezone.utc).isoformat()
        log_res = (
            client.table("visitor_entry_logs")
            .insert(
                {
                    "visitor_id": visitor_id,
                    "guard_profile_id": guard_profile_id,
                    "event_type": event_type,
                }
            )
            .execute()
        )
        visitor_updates: dict[str, Any] = {"status": new_visitor_status.value}
        if new_visitor_status == VisitorStatus.CHECKED_IN:
            visitor_updates["checked_in_at"] = now_iso
        elif new_visitor_status == VisitorStatus.CHECKED_OUT:
            visitor_updates["checked_out_at"] = now_iso
        client.table("visitors").update(visitor_updates).eq("id", visitor_id).execute()
        log_id = str(log_res.data[0]["id"])
        joined = (
            client.table("visitor_entry_logs")
            .select(VISITOR_LOG_SELECT)
            .eq("id", log_id)
            .limit(1)
            .execute()
        )
        return map_visitor_entry_log(joined.data[0] if joined.data else log_res.data[0])

    def create_grocery_request(
        self,
        resident_id: str,
        apartment_id: str,
        product: str,
        quantity: float,
        unit: str,
        requested_for: date,
        access_token: str | None = None,
    ) -> GroceryRequestResponse:
        client = self._client(access_token)
        res = (
            client.table("grocery_requests")
            .insert(
                {
                    "resident_id": resident_id,
                    "apartment_id": apartment_id,
                    "product": product,
                    "quantity": quantity,
                    "unit": unit,
                    "requested_for": requested_for.isoformat(),
                    "status": "open",
                }
            )
            .execute()
        )
        rid = str(res.data[0]["id"])
        fetched = (
            client.table("grocery_requests")
            .select(GROCERY_SELECT)
            .eq("id", rid)
            .limit(1)
            .execute()
        )
        return map_grocery_request(fetched.data[0] if fetched.data else res.data[0])

    def list_grocery_requests(
        self,
        resident_id: str | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[GroceryRequestResponse], int]:
        query = self._client(access_token).table("grocery_requests").select(
            GROCERY_SELECT, count="exact"
        )
        if resident_id is not None:
            query = query.eq("resident_id", resident_id)
        res = (
            query.order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        items = [map_grocery_request(r) for r in (res.data or [])]
        return items, (res.count if res.count is not None else len(items))

    def list_vendors(self, access_token: str | None = None) -> list[VendorResponse]:
        res = (
            self._client(access_token)
            .table("vendors")
            .select("id, name, location_area, contact, source, active")
            .eq("active", True)
            .order("name")
            .execute()
        )
        return [map_vendor(r) for r in (res.data or [])]

    def list_vendor_quotes(
        self, vendor_id: str, access_token: str | None = None
    ) -> list[VendorQuoteResponse]:
        res = (
            self._client(access_token)
            .table("vendor_quotes")
            .select("id, vendor_id, product, unit, price, availability, quote_time, source_type")
            .eq("vendor_id", vendor_id)
            .order("product")
            .execute()
        )
        return [map_vendor_quote(r) for r in (res.data or [])]

    def list_group_orders(
        self, resident_id: str | None, access_token: str | None = None
    ) -> list[GroupOrderResponse]:
        res = (
            self._client(access_token)
            .table("group_orders")
            .select(GROUP_ORDER_SELECT)
            .order("created_at", desc=True)
            .execute()
        )
        orders = [map_group_order(r) for r in (res.data or [])]
        if resident_id is not None:
            orders = [
                o
                for o in orders
                if any(p.resident_id == resident_id for p in o.participants)
            ]
        return orders

    def get_group_order_by_id(
        self, order_id: str, access_token: str | None = None
    ) -> GroupOrderResponse | None:
        res = (
            self._client(access_token)
            .table("group_orders")
            .select(GROUP_ORDER_SELECT)
            .eq("id", order_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_group_order(rows[0]) if rows else None

    def record_group_order_decision(
        self,
        order_id: str,
        resident_id: str,
        decision: ParticipantApprovalDecision,
        access_token: str | None = None,
    ) -> GroupOrderResponse:
        client = self._client(access_token)
        now_iso = datetime.now(timezone.utc).isoformat()
        client.table("order_participants").update(
            {
                "approval_status": decision.value,
                "approved_at": now_iso if decision == ParticipantApprovalDecision.APPROVED else None,
            }
        ).eq("group_order_id", order_id).eq("resident_id", resident_id).execute()

        order = self.get_group_order_by_id(order_id, access_token)
        if not order:
            raise ApiError(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Group order not found.",
                error_code="GROUP_ORDER_NOT_FOUND",
            )

        statuses = {p.approval_status for p in order.participants}
        if "rejected" in statuses:
            client.table("group_orders").update({"approval_status": "rejected"}).eq(
                "id", order_id
            ).execute()
        elif statuses and statuses == {"approved"}:
            client.table("group_orders").update(
                {
                    "approval_status": "approved",
                    "proposal_status": "approved",
                    "order_status": "placed",
                }
            ).eq("id", order_id).execute()

        return self.get_group_order_by_id(order_id, access_token) or order

    def list_facilities(
        self, include_inactive: bool = False, access_token: str | None = None
    ) -> list[FacilityResponse]:
        query = self._client(access_token).table("facilities").select(FACILITY_SELECT)
        if not include_inactive:
            query = query.eq("active", True)
        res = query.order("name").execute()
        return [map_facility(r) for r in (res.data or [])]

    def create_facility(
        self, payload: FacilityCreate, access_token: str | None = None
    ) -> FacilityResponse:
        res = (
            self._client(access_token)
            .table("facilities")
            .insert(
                {
                    "name": payload.name.strip(),
                    "category": payload.category.strip().lower(),
                    "description": payload.description.strip(),
                    "location": payload.location.strip(),
                    "image_urls": payload.image_urls,
                    "capacity": payload.capacity,
                    "opening_hours": payload.opening_hours,
                    "booking_duration_minutes": payload.booking_duration_minutes,
                    "booking_charge": payload.booking_charge,
                    "booking_rules": payload.booking_rules.strip(),
                    "requires_approval": payload.requires_approval,
                    "max_advance_days": payload.max_advance_days,
                    "min_cancel_hours": payload.min_cancel_hours,
                    "blocked_dates": payload.blocked_dates,
                    "active": payload.active,
                }
            )
            .execute()
        )
        return map_facility(res.data[0])

    def update_facility(
        self,
        facility_id: str,
        payload: FacilityUpdate,
        access_token: str | None = None,
    ) -> FacilityResponse | None:
        updates = payload.model_dump(exclude_none=True)
        if updates:
            self._client(access_token).table("facilities").update(updates).eq(
                "id", facility_id
            ).execute()
        return self.get_facility_by_id(facility_id, access_token)

    def get_facility_by_id(
        self, facility_id: str, access_token: str | None = None
    ) -> FacilityResponse | None:
        res = (
            self._client(access_token)
            .table("facilities")
            .select(FACILITY_SELECT)
            .eq("id", facility_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_facility(rows[0]) if rows else None

    def list_confirmed_bookings_for_window(
        self,
        facility_id: str,
        window_start: datetime,
        window_end: datetime,
        access_token: str | None = None,
    ) -> list[BookingResponse]:
        res = (
            self._client(access_token)
            .table("bookings")
            .select(BOOKING_SELECT)
            .eq("facility_id", facility_id)
            .in_(
                "status",
                [BookingStatus.CONFIRMED.value, BookingStatus.PENDING_APPROVAL.value],
            )
            .lt("start_at", window_end.isoformat())
            .gt("end_at", window_start.isoformat())
            .order("start_at")
            .execute()
        )
        return [map_booking(r) for r in (res.data or [])]

    def create_booking(
        self,
        facility_id: str,
        resident_id: str,
        start_at: datetime,
        end_at: datetime,
        purpose: str | None,
        participants_count: int = 1,
        booking_reference: str | None = None,
        initial_status: BookingStatus = BookingStatus.CONFIRMED,
        access_token: str | None = None,
    ) -> BookingResponse:
        client = self._client(access_token)
        try:
            res = (
                client.table("bookings")
                .insert(
                    {
                        "facility_id": facility_id,
                        "resident_id": resident_id,
                        "start_at": start_at.isoformat(),
                        "end_at": end_at.isoformat(),
                        "participants_count": participants_count,
                        "purpose": purpose,
                        "booking_reference": booking_reference,
                        "status": initial_status.value,
                    }
                )
                .execute()
            )
        except Exception as exc:
            raise ApiError(
                status_code=status.HTTP_409_CONFLICT,
                detail="Selected time slot overlaps an existing booking.",
                error_code="BOOKING_CONFLICT",
            ) from exc

        if not res.data:
            raise ApiError(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to save booking.",
                error_code="BOOKING_CREATE_FAILED",
            )
        bid = str(res.data[0]["id"])
        return self.get_booking_by_id(bid, access_token) or map_booking(res.data[0])

    def review_booking(
        self,
        booking_id: str,
        new_status: BookingStatus,
        reviewed_by: str,
        approval_note: str | None,
        access_token: str | None = None,
    ) -> BookingResponse | None:
        self._client(access_token).table("bookings").update(
            {
                "status": new_status.value,
                "reviewed_by": reviewed_by,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
                "approval_note": approval_note,
            }
        ).eq("id", booking_id).execute()
        return self.get_booking_by_id(booking_id, access_token)

    def list_bookings(
        self,
        resident_id: str | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[BookingResponse], int]:
        query = self._client(access_token).table("bookings").select(
            BOOKING_SELECT, count="exact"
        )
        if resident_id is not None:
            query = query.eq("resident_id", resident_id)
        res = (
            query.order("start_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        items = [map_booking(r) for r in (res.data or [])]
        return items, (res.count if res.count is not None else len(items))

    def get_booking_by_id(
        self, booking_id: str, access_token: str | None = None
    ) -> BookingResponse | None:
        res = (
            self._client(access_token)
            .table("bookings")
            .select(BOOKING_SELECT)
            .eq("id", booking_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_booking(rows[0]) if rows else None

    def cancel_booking(
        self, booking_id: str, access_token: str | None = None
    ) -> BookingResponse | None:
        self._client(access_token).table("bookings").update(
            {"status": BookingStatus.CANCELLED.value}
        ).eq("id", booking_id).execute()
        return self.get_booking_by_id(booking_id, access_token)

    def save_complaint_ai_suggestion(
        self,
        complaint_id: str,
        suggested_category: ComplaintCategory,
        suggested_priority: ComplaintPriority,
        confidence: float,
        reason: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        self._client(access_token).table("complaints").update(
            {
                "ai_suggested_category": suggested_category.value,
                "ai_suggested_priority": suggested_priority.value,
                "ai_confidence": round(confidence, 3),
                "ai_reason": reason[:500],
            }
        ).eq("id", complaint_id).execute()
        return self.get_complaint_by_id(complaint_id, access_token)

    def confirm_complaint_resolution(
        self,
        complaint_id: str,
        confirmed_by: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        client = self._client(access_token)
        now_iso = datetime.now(timezone.utc).isoformat()
        client.table("complaints").update(
            {
                "status": ComplaintStatus.CLOSED.value,
                "resolution_confirmed_by": confirmed_by,
                "resolution_confirmed_at": now_iso,
            }
        ).eq("id", complaint_id).execute()
        client.table("work_orders").update({"status": WorkOrderStatus.CLOSED.value}).eq(
            "complaint_id", complaint_id
        ).eq("status", WorkOrderStatus.RESOLVED.value).execute()
        return self.get_complaint_by_id(complaint_id, access_token)

    def list_resident_ids_for_apartment(
        self, apartment_id: str, access_token: str | None = None
    ) -> list[str]:
        now_iso = datetime.now(timezone.utc).isoformat()
        res = (
            self._client(access_token)
            .table("resident_apartments")
            .select("resident_id, active_to")
            .eq("apartment_id", apartment_id)
            .lte("active_from", now_iso)
            .execute()
        )
        ids: list[str] = []
        for row in res.data or []:
            active_to = row.get("active_to")
            if not active_to or str(active_to) > now_iso:
                ids.append(str(row["resident_id"]))
        return ids

    def list_all_vendor_quotes(
        self, product_query: str | None = None, access_token: str | None = None
    ) -> list[VendorQuoteResponse]:
        query = (
            self._client(access_token)
            .table("vendor_quotes")
            .select("id, vendor_id, product, unit, price, availability, quote_time, source_type")
        )
        if product_query:
            query = query.ilike("product", f"%{product_query.strip()}%")
        res = query.order("price").execute()
        return [map_vendor_quote(r) for r in (res.data or [])]

    def create_group_order_proposal(
        self,
        vendor_id: str,
        product: str,
        total_quantity: float,
        unit: str,
        unit_price: float,
        source_type: str,
        expires_at: datetime,
        shares: list[dict[str, Any]],
        price_snapshot_hash: str,
        request_ids: list[str],
        access_token: str | None = None,
    ) -> GroupOrderResponse:
        client = self._client(access_token)
        total_estimate = round(total_quantity * unit_price, 2)
        order_res = (
            client.table("group_orders")
            .insert(
                {
                    "proposal_status": "open_for_approval",
                    "vendor_id": vendor_id,
                    "total_estimate": total_estimate,
                    "approval_status": "pending",
                    "order_status": "pending",
                    "source_type": source_type,
                    "expires_at": expires_at.isoformat(),
                    "price_snapshot_hash": price_snapshot_hash,
                }
            )
            .execute()
        )
        order_id = str(order_res.data[0]["id"])
        client.table("group_order_items").insert(
            {
                "group_order_id": order_id,
                "product": product,
                "quantity": total_quantity,
                "unit": unit,
                "unit_price": unit_price,
                "line_total": total_estimate,
            }
        ).execute()
        for share in shares:
            client.table("order_participants").insert(
                {
                    "group_order_id": order_id,
                    "resident_id": share["resident_id"],
                    "quantity_share": share["quantity_share"],
                    "amount_share": share["amount_share"],
                    "approval_status": "pending",
                }
            ).execute()
        if request_ids:
            client.table("grocery_requests").update({"status": "aggregated"}).in_(
                "id", request_ids
            ).execute()
        return self.get_group_order_by_id(order_id, access_token) or map_group_order(
            order_res.data[0]
        )

    def update_group_order_status(
        self, order_id: str, order_status: str, access_token: str | None = None
    ) -> GroupOrderResponse | None:
        self._client(access_token).table("group_orders").update(
            {"order_status": order_status}
        ).eq("id", order_id).execute()
        return self.get_group_order_by_id(order_id, access_token)

    def update_group_order_price_invalidate_approvals(
        self,
        order_id: str,
        new_total_estimate: float,
        price_snapshot_hash: str,
        access_token: str | None = None,
    ) -> GroupOrderResponse | None:
        client = self._client(access_token)
        client.table("group_orders").update(
            {
                "total_estimate": new_total_estimate,
                "approval_status": "pending",
                "proposal_status": "open_for_approval",
                "order_status": "pending",
                "price_snapshot_hash": price_snapshot_hash,
            }
        ).eq("id", order_id).execute()
        client.table("order_participants").update(
            {"approval_status": "pending", "approved_at": None}
        ).eq("group_order_id", order_id).execute()
        return self.get_group_order_by_id(order_id, access_token)

    def mark_booking_reminder_sent(
        self, booking_id: str, access_token: str | None = None
    ) -> None:
        self._client(access_token).table("bookings").update(
            {"reminder_sent_at": datetime.now(timezone.utc).isoformat()}
        ).eq("id", booking_id).execute()

    def create_notification(
        self,
        recipient_id: str,
        channel: str,
        event_type: str,
        title: str,
        body: str,
        delivery_status: str = "sent",
        safe_error_details: str | None = None,
        category: str = "general",
        priority: str = "normal",
        deep_link: str | None = None,
        dedupe_key: str | None = None,
        access_token: str | None = None,
    ) -> NotificationResponse:
        row: dict[str, Any] = {
            "recipient_id": recipient_id,
            "channel": channel,
            "event_type": event_type,
            "category": category,
            "priority": priority,
            "deep_link": deep_link,
            "dedupe_key": dedupe_key,
            "title": title,
            "body": body,
            "delivery_status": delivery_status,
            "safe_error_details": safe_error_details,
        }
        try:
            res = self._client(access_token).table("notifications").insert(row).execute()
        except Exception as exc:
            if "42703" not in str(exc) and "does not exist" not in str(exc):
                raise
            # Fallback if older notifications table lacks extended columns
            for k in ("category", "priority", "deep_link", "dedupe_key"):
                row.pop(k, None)
            res = self._client(access_token).table("notifications").insert(row).execute()
        return map_notification(res.data[0])

    def notification_exists_by_dedupe_key(
        self, recipient_id: str, dedupe_key: str, access_token: str | None = None
    ) -> bool:
        try:
            res = (
                self._client(access_token)
                .table("notifications")
                .select("id")
                .eq("recipient_id", recipient_id)
                .eq("dedupe_key", dedupe_key)
                .limit(1)
                .execute()
            )
            return bool(res.data)
        except Exception:
            return False

    def list_notifications(
        self, recipient_id: str, limit: int = 30, access_token: str | None = None
    ) -> list[NotificationResponse]:
        res = (
            self._client(access_token)
            .table("notifications")
            .select("*")
            .eq("recipient_id", recipient_id)
            .order("sent_at", desc=True)
            .limit(limit)
            .execute()
        )
        return [map_notification(r) for r in (res.data or [])]

    def mark_notification_read(
        self, notification_id: str, recipient_id: str, access_token: str | None = None
    ) -> NotificationResponse | None:
        res = (
            self._client(access_token)
            .table("notifications")
            .update({"read_at": datetime.now(timezone.utc).isoformat()})
            .eq("id", notification_id)
            .eq("recipient_id", recipient_id)
            .execute()
        )
        rows = res.data or []
        return map_notification(rows[0]) if rows else None

    def mark_all_notifications_read(
        self, recipient_id: str, access_token: str | None = None
    ) -> int:
        res = (
            self._client(access_token)
            .table("notifications")
            .update({"read_at": datetime.now(timezone.utc).isoformat()})
            .eq("recipient_id", recipient_id)
            .is_("read_at", "null")
            .execute()
        )
        return len(res.data or [])

    def get_notification_preferences(
        self, user_id: str, access_token: str | None = None
    ) -> NotificationPreferenceResponse:
        res = (
            self._client(access_token)
            .table("notification_preferences")
            .select("*")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        if rows:
            return map_notification_preference(rows[0])
        return NotificationPreferenceResponse(user_id=user_id)

    def upsert_notification_preferences(
        self,
        user_id: str,
        payload: NotificationPreferenceUpdate,
        access_token: str | None = None,
    ) -> NotificationPreferenceResponse:
        current = self.get_notification_preferences(user_id, access_token)
        row = {
            "user_id": user_id,
            "in_app_enabled": payload.in_app_enabled if payload.in_app_enabled is not None else current.in_app_enabled,
            "realtime_enabled": payload.realtime_enabled if payload.realtime_enabled is not None else current.realtime_enabled,
            "email_enabled": payload.email_enabled if payload.email_enabled is not None else current.email_enabled,
            "push_enabled": payload.push_enabled if payload.push_enabled is not None else current.push_enabled,
            "quiet_hours_start": payload.quiet_hours_start if payload.quiet_hours_start is not None else current.quiet_hours_start,
            "quiet_hours_end": payload.quiet_hours_end if payload.quiet_hours_end is not None else current.quiet_hours_end,
        }
        res = (
            self._client(access_token)
            .table("notification_preferences")
            .upsert(row, on_conflict="user_id")
            .execute()
        )
        return map_notification_preference(res.data[0])

    def record_audit_log(
        self,
        actor_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        metadata: dict[str, Any] | None = None,
        access_token: str | None = None,
    ) -> AuditLogResponse:
        res = (
            self._client(access_token)
            .table("audit_logs")
            .insert(
                {
                    "actor_id": actor_id,
                    "action": action,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "metadata": metadata or {},
                }
            )
            .execute()
        )
        return map_audit_log(res.data[0])

    def list_audit_logs(
        self, limit: int = 50, access_token: str | None = None
    ) -> list[AuditLogResponse]:
        res = (
            self._client(access_token)
            .table("audit_logs")
            .select("*")
            .order("timestamp", desc=True)
            .limit(limit)
            .execute()
        )
        return [map_audit_log(r) for r in (res.data or [])]

    def record_agent_log(
        self,
        execution_id: str,
        actor_id: str,
        agent: str,
        tool: str,
        exec_status: str,
        input_summary: dict[str, Any],
        safe_result_summary: dict[str, Any],
        error_code: str | None = None,
        idempotency_key: str | None = None,
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
        access_token: str | None = None,
    ) -> AgentExecutionSummary:
        now = datetime.now(timezone.utc)
        res = (
            self._client(access_token)
            .table("agent_execution_logs")
            .insert(
                {
                    "execution_id": execution_id,
                    "actor_id": actor_id,
                    "agent": agent,
                    "tool": tool,
                    "status": exec_status,
                    "input_summary": input_summary,
                    "safe_result_summary": safe_result_summary,
                    "error_code": error_code,
                    "idempotency_key": idempotency_key,
                    "started_at": (started_at or now).isoformat(),
                    "finished_at": (finished_at or now).isoformat(),
                }
            )
            .execute()
        )
        return map_agent_log(res.data[0])

    def list_agent_logs(
        self,
        actor_id: str | None = None,
        execution_id: str | None = None,
        limit: int = 100,
        access_token: str | None = None,
    ) -> list[AgentExecutionSummary]:
        query = self._client(access_token).table("agent_execution_logs").select("*")
        if actor_id is not None:
            query = query.eq("actor_id", actor_id)
        if execution_id is not None:
            query = query.eq("execution_id", execution_id)
        res = query.order("started_at", desc=True).limit(limit).execute()
        return [map_agent_log(r) for r in (res.data or [])]

    def get_idempotency_record(
        self, idempotency_key: str, actor_id: str, access_token: str | None = None
    ) -> dict[str, Any] | None:
        res = (
            self._client(access_token)
            .table("idempotency_records")
            .select("result_json")
            .eq("idempotency_key", idempotency_key)
            .eq("actor_id", actor_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return rows[0]["result_json"] if rows else None

    def save_idempotency_record(
        self,
        idempotency_key: str,
        actor_id: str,
        tool_name: str,
        result_json: dict[str, Any],
        access_token: str | None = None,
    ) -> None:
        self._client(access_token).table("idempotency_records").upsert(
            {
                "idempotency_key": idempotency_key,
                "actor_id": actor_id,
                "tool_name": tool_name,
                "result_json": result_json,
            },
            on_conflict="idempotency_key",
        ).execute()

    def list_family_members(
        self, resident_id: str, access_token: str | None = None
    ) -> list[FamilyMemberResponse]:
        res = (
            self._client(access_token)
            .table("family_members")
            .select("*")
            .eq("resident_id", resident_id)
            .order("created_at")
            .execute()
        )
        return [map_family_member(r) for r in (res.data or [])]

    def create_family_member(
        self,
        resident_id: str,
        apartment_id: str | None,
        full_name: str,
        relationship: FamilyRelationship,
        age: int | None,
        phone: str | None,
        access_token: str | None = None,
    ) -> FamilyMemberResponse:
        res = (
            self._client(access_token)
            .table("family_members")
            .insert(
                {
                    "resident_id": resident_id,
                    "apartment_id": apartment_id,
                    "full_name": full_name,
                    "relationship": relationship.value,
                    "age": age,
                    "phone": phone,
                }
            )
            .execute()
        )
        return map_family_member(res.data[0])

    def delete_family_member(
        self, member_id: str, resident_id: str, access_token: str | None = None
    ) -> bool:
        res = (
            self._client(access_token)
            .table("family_members")
            .delete()
            .eq("id", member_id)
            .eq("resident_id", resident_id)
            .execute()
        )
        return bool(res.data)

    def list_community_notices(
        self, access_token: str | None = None
    ) -> list[CommunityNoticeResponse]:
        res = (
            self._client(access_token)
            .table("community_notices")
            .select("*")
            .order("pinned", desc=True)
            .order("created_at", desc=True)
            .limit(30)
            .execute()
        )
        return [map_community_notice(r) for r in (res.data or [])]

    def create_community_notice(
        self,
        title: str,
        content: str,
        category: NoticeCategory,
        pinned: bool,
        published_by: str,
        access_token: str | None = None,
    ) -> CommunityNoticeResponse:
        res = (
            self._client(access_token)
            .table("community_notices")
            .insert(
                {
                    "title": title,
                    "content": content,
                    "category": category.value,
                    "pinned": pinned,
                    "published_by": published_by,
                }
            )
            .execute()
        )
        return map_community_notice(res.data[0])

    def list_community_events(
        self, access_token: str | None = None
    ) -> list[CommunityEventResponse]:
        res = (
            self._client(access_token)
            .table("community_events")
            .select("*")
            .order("event_date")
            .limit(30)
            .execute()
        )
        return [map_community_event(r) for r in (res.data or [])]

    def create_community_event(
        self,
        title: str,
        description: str,
        location: str,
        event_date: datetime,
        organizer: str,
        access_token: str | None = None,
    ) -> CommunityEventResponse:
        res = (
            self._client(access_token)
            .table("community_events")
            .insert(
                {
                    "title": title,
                    "description": description,
                    "location": location,
                    "event_date": event_date.isoformat(),
                    "organizer": organizer,
                }
            )
            .execute()
        )
        return map_community_event(res.data[0])

    def list_community_contacts(
        self, access_token: str | None = None
    ) -> list[CommunityContactResponse]:
        res = (
            self._client(access_token)
            .table("community_contacts")
            .select("*")
            .order("is_emergency", desc=True)
            .order("department")
            .execute()
        )
        return [map_community_contact(r) for r in (res.data or [])]

    def create_community_contact(
        self,
        name: str,
        role_title: str,
        department: str,
        phone: str,
        email: str | None,
        availability: str,
        is_emergency: bool,
        access_token: str | None = None,
    ) -> CommunityContactResponse:
        res = (
            self._client(access_token)
            .table("community_contacts")
            .insert(
                {
                    "name": name,
                    "role_title": role_title,
                    "department": department,
                    "phone": phone,
                    "email": email,
                    "availability": availability,
                    "is_emergency": is_emergency,
                }
            )
            .execute()
        )
        return map_community_contact(res.data[0])

    def list_visitor_gate_logs(
        self, limit: int = 30, access_token: str | None = None
    ) -> list[VisitorEntryLogResponse]:
        res = (
            self._client(access_token)
            .table("visitor_entry_logs")
            .select(VISITOR_LOG_SELECT)
            .order("event_at", desc=True)
            .limit(limit)
            .execute()
        )
        return [map_visitor_entry_log(r) for r in (res.data or [])]

    def list_admin_ids(self, access_token: str | None = None) -> list[str]:
        res = (
            self._client(access_token)
            .table("profiles")
            .select("id")
            .eq("role", UserRole.ADMIN.value)
            .execute()
        )
        return [str(r["id"]) for r in (res.data or [])]

    def create_delivery(
        self,
        apartment_id: str,
        resident_name: str | None,
        delivery_type: DeliveryType,
        vendor_or_carrier: str,
        courier_name: str,
        courier_mobile: str | None,
        tracking_reference: str | None,
        notes: str | None,
        recorded_by: str,
        access_token: str | None = None,
    ) -> DeliveryResponse:
        client = self._client(access_token)
        res = (
            client.table("deliveries")
            .insert(
                {
                    "apartment_id": apartment_id,
                    "resident_name": resident_name,
                    "delivery_type": delivery_type.value,
                    "vendor_or_carrier": vendor_or_carrier,
                    "courier_name": courier_name,
                    "courier_mobile": courier_mobile,
                    "tracking_reference": tracking_reference,
                    "notes": notes,
                    "status": DeliveryStatus.AT_GATE.value,
                    "recorded_by": recorded_by,
                }
            )
            .execute()
        )
        did = str(res.data[0]["id"])
        return self.get_delivery_by_id(did, access_token) or map_delivery(res.data[0])

    def list_deliveries(
        self,
        apartment_ids: list[str] | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[DeliveryResponse]:
        if apartment_ids is not None and len(apartment_ids) == 0:
            return []
        query = self._client(access_token).table("deliveries").select(DELIVERY_SELECT)
        if apartment_ids is not None:
            query = query.in_("apartment_id", apartment_ids)
        res = query.order("received_at", desc=True).limit(limit).execute()
        return [map_delivery(r) for r in (res.data or [])]

    def get_delivery_by_id(
        self, delivery_id: str, access_token: str | None = None
    ) -> DeliveryResponse | None:
        res = (
            self._client(access_token)
            .table("deliveries")
            .select(DELIVERY_SELECT)
            .eq("id", delivery_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_delivery(rows[0]) if rows else None

    def update_delivery_status(
        self, delivery_id: str, new_status: DeliveryStatus, access_token: str | None = None
    ) -> DeliveryResponse | None:
        updates: dict[str, Any] = {"status": new_status.value}
        if new_status == DeliveryStatus.COLLECTED:
            updates["collected_at"] = datetime.now(timezone.utc).isoformat()
        self._client(access_token).table("deliveries").update(updates).eq(
            "id", delivery_id
        ).execute()
        return self.get_delivery_by_id(delivery_id, access_token)

    def create_security_alert(
        self,
        title: str,
        description: str,
        alert_type: AlertType,
        severity: AlertSeverity,
        location: str,
        reported_by: str,
        access_token: str | None = None,
    ) -> SecurityAlertResponse:
        res = (
            self._client(access_token)
            .table("security_alerts")
            .insert(
                {
                    "title": title,
                    "description": description,
                    "alert_type": alert_type.value,
                    "severity": severity.value,
                    "location": location,
                    "status": AlertStatus.OPEN.value,
                    "reported_by": reported_by,
                }
            )
            .execute()
        )
        return map_security_alert(res.data[0])

    def list_security_alerts(
        self, limit: int = 50, access_token: str | None = None
    ) -> list[SecurityAlertResponse]:
        res = (
            self._client(access_token)
            .table("security_alerts")
            .select("*")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return [map_security_alert(r) for r in (res.data or [])]

    def get_security_alert_by_id(
        self, alert_id: str, access_token: str | None = None
    ) -> SecurityAlertResponse | None:
        res = (
            self._client(access_token)
            .table("security_alerts")
            .select("*")
            .eq("id", alert_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_security_alert(rows[0]) if rows else None

    def update_security_alert_status(
        self,
        alert_id: str,
        new_status: AlertStatus,
        resolved_by: str | None,
        access_token: str | None = None,
    ) -> SecurityAlertResponse | None:
        updates: dict[str, Any] = {"status": new_status.value}
        if new_status == AlertStatus.RESOLVED:
            updates["resolved_by"] = resolved_by
            updates["resolved_at"] = datetime.now(timezone.utc).isoformat()
        self._client(access_token).table("security_alerts").update(updates).eq(
            "id", alert_id
        ).execute()
        return self.get_security_alert_by_id(alert_id, access_token)

    def list_resident_ids(self, access_token: str | None = None) -> list[str]:
        res = (
            self._client(access_token)
            .table("profiles")
            .select("id")
            .eq("role", UserRole.RESIDENT.value)
            .execute()
        )
        return [str(r["id"]) for r in (res.data or [])]

    def list_grocery_categories(
        self, access_token: str | None = None
    ) -> list[GroceryCategoryResponse]:
        res = (
            self._client(access_token)
            .table("grocery_categories")
            .select("*")
            .order("sort_order")
            .execute()
        )
        return [map_grocery_category(r) for r in (res.data or [])]

    def get_grocery_category_by_id(
        self, category_id: str, access_token: str | None = None
    ) -> GroceryCategoryResponse | None:
        res = (
            self._client(access_token)
            .table("grocery_categories")
            .select("*")
            .eq("id", category_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_grocery_category(rows[0]) if rows else None

    def list_grocery_products(
        self,
        category_id: str | None = None,
        include_inactive: bool = False,
        access_token: str | None = None,
    ) -> list[GroceryProductResponse]:
        q = (
            self._client(access_token)
            .table("grocery_products")
            .select("*, grocery_categories(slug, name), inventory(stock_quantity, reserved_quantity)")
        )
        if category_id:
            q = q.eq("category_id", category_id)
        if not include_inactive:
            q = q.eq("active", True)
        res = q.order("name").execute()
        return [map_grocery_product(r) for r in (res.data or [])]

    def get_grocery_product_by_id(
        self, product_id: str, access_token: str | None = None
    ) -> GroceryProductResponse | None:
        res = (
            self._client(access_token)
            .table("grocery_products")
            .select("*, grocery_categories(slug, name), inventory(stock_quantity, reserved_quantity)")
            .eq("id", product_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_grocery_product(rows[0]) if rows else None

    def create_grocery_product(
        self, payload: GroceryProductCreate, access_token: str | None = None
    ) -> GroceryProductResponse:
        client = self._client(access_token)
        res = (
            client.table("grocery_products")
            .insert(
                {
                    "category_id": str(payload.category_id),
                    "name": payload.name,
                    "description": payload.description,
                    "unit": payload.unit,
                    "price": payload.price,
                    "bulk_price": payload.bulk_price,
                    "min_bulk_quantity": payload.min_bulk_quantity,
                    "image_url": payload.image_url,
                    "active": payload.active,
                }
            )
            .execute()
        )
        product_id = str(res.data[0]["id"])
        client.table("inventory").upsert(
            {
                "product_id": product_id,
                "stock_quantity": payload.stock_quantity,
                "reserved_quantity": 0,
            }
        ).execute()
        created = self.get_grocery_product_by_id(product_id, access_token)
        assert created is not None
        return created

    def update_grocery_product(
        self, product_id: str, payload: GroceryProductUpdate, access_token: str | None = None
    ) -> GroceryProductResponse | None:
        client = self._client(access_token)
        existing = self.get_grocery_product_by_id(product_id, access_token)
        if not existing:
            return None
        updates: dict[str, Any] = {}
        for field in (
            "name",
            "description",
            "unit",
            "price",
            "bulk_price",
            "min_bulk_quantity",
            "image_url",
            "active",
        ):
            val = getattr(payload, field)
            if val is not None:
                updates[field] = val
        if updates:
            client.table("grocery_products").update(updates).eq("id", product_id).execute()
        if payload.stock_quantity is not None:
            client.table("inventory").upsert(
                {
                    "product_id": product_id,
                    "stock_quantity": payload.stock_quantity,
                }
            ).execute()
        return self.get_grocery_product_by_id(product_id, access_token)

    def list_cart_items(
        self, resident_id: str, access_token: str | None = None
    ) -> list[CartItemResponse]:
        res = (
            self._client(access_token)
            .table("shopping_carts")
            .select(
                "id, resident_id, product_id, quantity, grocery_products(id, name, unit, price, image_url, inventory(stock_quantity))"
            )
            .eq("resident_id", resident_id)
            .order("updated_at", desc=True)
            .execute()
        )
        return [map_cart_item(r) for r in (res.data or [])]

    def upsert_cart_item(
        self, resident_id: str, product_id: str, quantity: float, access_token: str | None = None
    ) -> CartItemResponse:
        client = self._client(access_token)
        client.table("shopping_carts").upsert(
            {
                "resident_id": resident_id,
                "product_id": product_id,
                "quantity": quantity,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="resident_id,product_id",
        ).execute()
        items = self.list_cart_items(resident_id, access_token)
        for item in items:
            if item.product_id == product_id:
                return item
        raise ApiError(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist shopping cart item.",
            error_code="CART_PERSIST_FAILED",
        )

    def remove_cart_item(
        self, resident_id: str, product_id: str, access_token: str | None = None
    ) -> bool:
        res = (
            self._client(access_token)
            .table("shopping_carts")
            .delete()
            .eq("resident_id", resident_id)
            .eq("product_id", product_id)
            .execute()
        )
        return bool(res.data)

    def clear_cart(self, resident_id: str, access_token: str | None = None) -> None:
        self._client(access_token).table("shopping_carts").delete().eq(
            "resident_id", resident_id
        ).execute()

    def create_grocery_order(
        self,
        resident_id: str,
        apartment_id: str,
        fulfillment_type: FulfillmentType,
        subtotal: float,
        delivery_charge: float,
        total_price: float,
        notes: str | None,
        items: list[dict[str, Any]],
        access_token: str | None = None,
    ) -> GroceryOrderResponse:
        client = self._client(access_token)
        order_ref = f"GRO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:4].upper()}"
        order_res = (
            client.table("grocery_orders")
            .insert(
                {
                    "order_reference": order_ref,
                    "resident_id": resident_id,
                    "apartment_id": apartment_id,
                    "fulfillment_type": fulfillment_type.value,
                    "subtotal": subtotal,
                    "delivery_charge": delivery_charge,
                    "total_price": total_price,
                    "status": MarketplaceOrderStatus.ORDER_PLACED.value,
                    "notes": notes,
                }
            )
            .execute()
        )
        order_id = str(order_res.data[0]["id"])
        line_rows = [
            {
                "order_id": order_id,
                "product_id": str(it["product_id"]),
                "product_name": it["product_name"],
                "unit": it["unit"],
                "quantity": it["quantity"],
                "unit_price": it["unit_price"],
                "line_total": it["line_total"],
            }
            for it in items
        ]
        if line_rows:
            client.table("grocery_order_items").insert(line_rows).execute()
        created = self.get_grocery_order_by_id(order_id, access_token)
        assert created is not None
        return created

    def list_grocery_orders(
        self, resident_id: str | None = None, access_token: str | None = None
    ) -> list[GroceryOrderResponse]:
        q = (
            self._client(access_token)
            .table("grocery_orders")
            .select("*, apartments(block, unit_number), grocery_order_items(*)")
        )
        if resident_id:
            q = q.eq("resident_id", resident_id)
        res = q.order("created_at", desc=True).limit(100).execute()
        return [map_grocery_order(r) for r in (res.data or [])]

    def get_grocery_order_by_id(
        self, order_id: str, access_token: str | None = None
    ) -> GroceryOrderResponse | None:
        res = (
            self._client(access_token)
            .table("grocery_orders")
            .select("*, apartments(block, unit_number), grocery_order_items(*)")
            .eq("id", order_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_grocery_order(rows[0]) if rows else None

    def update_grocery_order_status(
        self,
        order_id: str,
        new_status: MarketplaceOrderStatus,
        access_token: str | None = None,
    ) -> GroceryOrderResponse | None:
        self._client(access_token).table("grocery_orders").update(
            {"status": new_status.value}
        ).eq("id", order_id).execute()
        return self.get_grocery_order_by_id(order_id, access_token)

    def adjust_product_stock(
        self, product_id: str, delta: float, access_token: str | None = None
    ) -> None:
        client = self._client(access_token)
        inv_res = (
            client.table("inventory")
            .select("stock_quantity")
            .eq("product_id", product_id)
            .limit(1)
            .execute()
        )
        current = float(inv_res.data[0]["stock_quantity"]) if inv_res.data else 0.0
        updated = max(0.0, round(current + delta, 2))
        client.table("inventory").upsert(
            {"product_id": product_id, "stock_quantity": updated}
        ).execute()

    def create_group_campaign(
        self,
        product_id: str,
        title: str,
        target_quantity: float,
        unit: str,
        unit_price: float,
        bulk_unit_price: float,
        expires_in_hours: int,
        recommended_by_ai: bool,
        ai_rationale: str | None,
        product_name: str,
        access_token: str | None = None,
    ) -> GroupCampaignResponse:
        client = self._client(access_token)
        ref = f"GRP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:4].upper()}"
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=expires_in_hours)).isoformat()
        res = (
            client.table("group_purchase_campaigns")
            .insert(
                {
                    "campaign_reference": ref,
                    "product_id": product_id,
                    "title": title,
                    "target_quantity": target_quantity,
                    "current_quantity": 0,
                    "unit": unit,
                    "unit_price": unit_price,
                    "bulk_unit_price": bulk_unit_price,
                    "status": CampaignStatus.OPEN.value,
                    "recommended_by_ai": recommended_by_ai,
                    "ai_rationale": ai_rationale,
                    "expires_at": expires_at,
                }
            )
            .execute()
        )
        campaign_id = str(res.data[0]["id"])
        client.table("group_purchase_items").insert(
            {
                "campaign_id": campaign_id,
                "product_id": product_id,
                "product_name": product_name,
                "quantity": target_quantity,
                "unit": unit,
                "bulk_unit_price": bulk_unit_price,
            }
        ).execute()
        created = self.get_group_campaign_by_id(campaign_id, access_token)
        assert created is not None
        return created

    def list_group_campaigns(
        self, access_token: str | None = None
    ) -> list[GroupCampaignResponse]:
        res = (
            self._client(access_token)
            .table("group_purchase_campaigns")
            .select("*, grocery_products(name), group_purchase_participants(*)")
            .order("created_at", desc=True)
            .limit(80)
            .execute()
        )
        return [map_group_campaign(r) for r in (res.data or [])]

    def get_group_campaign_by_id(
        self, campaign_id: str, access_token: str | None = None
    ) -> GroupCampaignResponse | None:
        res = (
            self._client(access_token)
            .table("group_purchase_campaigns")
            .select("*, grocery_products(name), group_purchase_participants(*)")
            .eq("id", campaign_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_group_campaign(rows[0]) if rows else None

    def join_group_campaign(
        self,
        campaign_id: str,
        resident_id: str,
        quantity: float,
        estimated_cost: float,
        new_status: CampaignStatus,
        access_token: str | None = None,
    ) -> GroupCampaignResponse:
        client = self._client(access_token)
        client.table("group_purchase_participants").upsert(
            {
                "campaign_id": campaign_id,
                "resident_id": resident_id,
                "quantity": quantity,
                "estimated_cost": estimated_cost,
                "approval_status": "approved",
            },
            on_conflict="campaign_id,resident_id",
        ).execute()
        part_res = (
            client.table("group_purchase_participants")
            .select("quantity")
            .eq("campaign_id", campaign_id)
            .execute()
        )
        total_qty = round(sum(float(p["quantity"]) for p in (part_res.data or [])), 2)
        camp = self.get_group_campaign_by_id(campaign_id, access_token)
        target = camp.target_quantity if camp else total_qty
        resolved_status = new_status.value
        if resolved_status == CampaignStatus.OPEN.value and total_qty >= target:
            resolved_status = CampaignStatus.TARGET_REACHED.value
        client.table("group_purchase_campaigns").update(
            {
                "current_quantity": total_qty,
                "status": resolved_status,
            }
        ).eq("id", campaign_id).execute()
        updated = self.get_group_campaign_by_id(campaign_id, access_token)
        assert updated is not None
        return updated

    def approve_group_campaign(
        self,
        campaign_id: str,
        approved_by: str,
        access_token: str | None = None,
    ) -> GroupCampaignResponse | None:
        self._client(access_token).table("group_purchase_campaigns").update(
            {
                "status": CampaignStatus.ADMIN_APPROVED.value,
                "approved_by": approved_by,
                "approved_at": datetime.now(timezone.utc).isoformat(),
            }
        ).eq("id", campaign_id).execute()
        return self.get_group_campaign_by_id(campaign_id, access_token)

    def update_group_campaign_status(
        self,
        campaign_id: str,
        new_status: CampaignStatus,
        access_token: str | None = None,
    ) -> GroupCampaignResponse | None:
        self._client(access_token).table("group_purchase_campaigns").update(
            {"status": new_status.value}
        ).eq("id", campaign_id).execute()
        return self.get_group_campaign_by_id(campaign_id, access_token)

    def list_ai_agents(
        self, access_token: str | None = None
    ) -> list[AIAgentResponse]:
        res = (
            self._client(access_token)
            .table("ai_agents")
            .select("*")
            .order("display_name")
            .execute()
        )
        rows = res.data or []
        if not rows:
            try:
                admin_client = self._client(None)
                for ag in DEFAULT_AI_AGENTS:
                    admin_client.table("ai_agents").upsert(
                        ag, on_conflict="agent_key"
                    ).execute()
                res = (
                    self._client(access_token)
                    .table("ai_agents")
                    .select("*")
                    .order("display_name")
                    .execute()
                )
                rows = res.data or []
            except Exception:
                pass
        return [map_ai_agent(r) for r in rows]

    def get_ai_agent(
        self, agent_key: str, access_token: str | None = None
    ) -> AIAgentResponse | None:
        res = (
            self._client(access_token)
            .table("ai_agents")
            .select("*")
            .eq("agent_key", agent_key)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_ai_agent(rows[0]) if rows else None

    def set_ai_agent_enabled(
        self, agent_key: str, enabled: bool, access_token: str | None = None
    ) -> AIAgentResponse | None:
        self._client(access_token).table("ai_agents").update({"enabled": enabled}).eq(
            "agent_key", agent_key
        ).execute()
        return self.get_ai_agent(agent_key, access_token)

    def record_agent_execution(
        self,
        execution_id: str,
        actor_id: str,
        actor_role: str,
        domain: str,
        specialist_agent: str,
        intent: str,
        trigger_event: str | None,
        llm_mode: str,
        approval_state: str,
        exec_status: str,
        summary: str,
        duration_ms: int,
        started_at: datetime,
        finished_at: datetime,
        access_token: str | None = None,
    ) -> AgentExecutionRecordResponse:
        res = (
            self._client(access_token)
            .table("agent_executions")
            .upsert(
                {
                    "execution_id": execution_id,
                    "actor_id": actor_id,
                    "actor_role": actor_role,
                    "domain": domain,
                    "specialist_agent": specialist_agent,
                    "intent": intent,
                    "trigger_event": trigger_event,
                    "llm_mode": llm_mode,
                    "approval_state": approval_state,
                    "status": exec_status,
                    "summary": summary[:1000],
                    "duration_ms": duration_ms,
                    "started_at": started_at.isoformat(),
                    "finished_at": finished_at.isoformat(),
                },
                on_conflict="execution_id",
            )
            .execute()
        )
        return map_agent_execution_record(res.data[0])

    def list_agent_executions(
        self,
        actor_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[AgentExecutionRecordResponse]:
        q = self._client(access_token).table("agent_executions").select("*")
        if actor_id:
            q = q.eq("actor_id", actor_id)
        res = q.order("started_at", desc=True).limit(limit).execute()
        return [map_agent_execution_record(r) for r in (res.data or [])]

    def list_workflow_definitions(
        self, access_token: str | None = None
    ) -> list[WorkflowDefinitionResponse]:
        res = (
            self._client(access_token)
            .table("workflow_definitions")
            .select("*")
            .order("name")
            .execute()
        )
        rows = res.data or []
        if not rows:
            try:
                admin_client = self._client(None)
                for wf in DEFAULT_WORKFLOW_DEFINITIONS:
                    admin_client.table("workflow_definitions").upsert(
                        wf, on_conflict="workflow_key"
                    ).execute()
                res = (
                    self._client(access_token)
                    .table("workflow_definitions")
                    .select("*")
                    .order("name")
                    .execute()
                )
                rows = res.data or []
            except Exception:
                pass
        return [map_workflow_definition(r) for r in rows]

    def get_workflow_execution_by_idempotency(
        self, idempotency_key: str, access_token: str | None = None
    ) -> WorkflowExecutionResponse | None:
        res = (
            self._client(access_token)
            .table("workflow_executions")
            .select("*, workflow_execution_steps(*)")
            .eq("idempotency_key", idempotency_key)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_workflow_execution(rows[0]) if rows else None

    def create_workflow_execution(
        self,
        workflow_id: str | None,
        workflow_key: str,
        trigger_event: str,
        entity_type: str,
        entity_id: str,
        actor_id: str,
        idempotency_key: str | None,
        max_retries: int,
        context: dict[str, Any],
        access_token: str | None = None,
    ) -> WorkflowExecutionResponse:
        res = (
            self._client(access_token)
            .table("workflow_executions")
            .insert(
                {
                    "workflow_id": workflow_id,
                    "workflow_key": workflow_key,
                    "trigger_event": trigger_event,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "actor_id": actor_id,
                    "idempotency_key": idempotency_key,
                    "status": WorkflowStatus.RUNNING.value,
                    "max_retries": max_retries,
                    "context": context,
                }
            )
            .execute()
        )
        created = self.get_workflow_execution_by_id(str(res.data[0]["id"]), access_token)
        assert created is not None
        return created

    def update_workflow_execution(
        self,
        execution_id: str,
        new_status: WorkflowStatus,
        retry_count: int | None = None,
        error_message: str | None = None,
        finished: bool = False,
        access_token: str | None = None,
    ) -> WorkflowExecutionResponse | None:
        updates: dict[str, Any] = {
            "status": new_status.value,
            "error_message": error_message,
        }
        if retry_count is not None:
            updates["retry_count"] = retry_count
        if finished:
            updates["finished_at"] = datetime.now(timezone.utc).isoformat()
        self._client(access_token).table("workflow_executions").update(updates).eq(
            "id", execution_id
        ).execute()
        return self.get_workflow_execution_by_id(execution_id, access_token)

    def list_workflow_executions(
        self,
        actor_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[WorkflowExecutionResponse]:
        q = (
            self._client(access_token)
            .table("workflow_executions")
            .select("*, workflow_execution_steps(*)")
        )
        if actor_id:
            q = q.eq("actor_id", actor_id)
        res = q.order("created_at", desc=True).limit(limit).execute()
        return [map_workflow_execution(r) for r in (res.data or [])]

    def get_workflow_execution_by_id(
        self, execution_id: str, access_token: str | None = None
    ) -> WorkflowExecutionResponse | None:
        res = (
            self._client(access_token)
            .table("workflow_executions")
            .select("*, workflow_execution_steps(*)")
            .eq("id", execution_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_workflow_execution(rows[0]) if rows else None

    def create_workflow_step(
        self,
        workflow_execution_id: str,
        step_order: int,
        step_name: str,
        action_type: str,
        agent_key: str | None,
        tool_name: str | None,
        step_status: str,
        input_summary: dict[str, Any],
        output_summary: dict[str, Any],
        error_message: str | None = None,
        duration_ms: int = 0,
        finished: bool = True,
        access_token: str | None = None,
    ) -> WorkflowExecutionStepResponse:
        now_iso = datetime.now(timezone.utc).isoformat()
        res = (
            self._client(access_token)
            .table("workflow_execution_steps")
            .insert(
                {
                    "workflow_execution_id": workflow_execution_id,
                    "step_order": step_order,
                    "step_name": step_name,
                    "action_type": action_type,
                    "agent_key": agent_key,
                    "tool_name": tool_name,
                    "status": step_status,
                    "input_summary": input_summary,
                    "output_summary": output_summary,
                    "error_message": error_message,
                    "duration_ms": duration_ms,
                    "started_at": now_iso,
                    "finished_at": now_iso if finished else None,
                }
            )
            .execute()
        )
        return map_workflow_step(res.data[0])

    def create_approval_request(
        self,
        workflow_execution_id: str | None,
        request_type: ApprovalRequestType,
        entity_type: str,
        entity_id: str,
        title: str,
        description: str,
        requested_by: str | None,
        assigned_role: str,
        target_user_id: str | None,
        metadata: dict[str, Any] | None = None,
        access_token: str | None = None,
    ) -> ApprovalRequestResponse:
        res = (
            self._client(access_token)
            .table("approval_requests")
            .insert(
                {
                    "workflow_execution_id": workflow_execution_id,
                    "request_type": request_type.value,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "title": title,
                    "description": description,
                    "requested_by": requested_by,
                    "assigned_role": assigned_role,
                    "target_user_id": target_user_id,
                    "status": ApprovalStatus.PENDING.value,
                    "metadata": metadata or {},
                }
            )
            .execute()
        )
        return map_approval_request(res.data[0])

    def list_approval_requests(
        self,
        assigned_role: str | None = None,
        target_user_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[ApprovalRequestResponse]:
        q = self._client(access_token).table("approval_requests").select("*")
        if assigned_role:
            q = q.eq("assigned_role", assigned_role)
        if target_user_id:
            q = q.eq("target_user_id", target_user_id)
        res = q.order("created_at", desc=True).limit(limit).execute()
        return [map_approval_request(r) for r in (res.data or [])]

    def get_approval_request_by_id(
        self, approval_id: str, access_token: str | None = None
    ) -> ApprovalRequestResponse | None:
        res = (
            self._client(access_token)
            .table("approval_requests")
            .select("*")
            .eq("id", approval_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return map_approval_request(rows[0]) if rows else None

    def decide_approval_request(
        self,
        approval_id: str,
        decision: ApprovalStatus,
        decided_by: str,
        note: str | None = None,
        access_token: str | None = None,
    ) -> ApprovalRequestResponse | None:
        self._client(access_token).table("approval_requests").update(
            {
                "status": decision.value,
                "decision_note": note,
                "decided_by": decided_by,
                "decided_at": datetime.now(timezone.utc).isoformat(),
            }
        ).eq("id", approval_id).execute()
        return self.get_approval_request_by_id(approval_id, access_token)
