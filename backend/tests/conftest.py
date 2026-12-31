"""Shared pytest fixtures for Nestly Sprint 1 & Week 2 API and authorization tests."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_repository, get_token_verifier
from app.core.config import Settings, get_settings
from app.core.security import ApiError, AuthenticatedIdentity
from app.main import create_app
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
    GroceryRequestStatus,
    GroupOrderItemResponse,
    GroupOrderResponse,
    OrderParticipantResponse,
    ParticipantApprovalDecision,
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
    GroceryProductCreate,
    GroceryProductResponse,
    GroceryProductUpdate,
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

APT_A101 = "11111111-1111-4111-8111-111111111101"
APT_A103 = "11111111-1111-4111-8111-111111111103"
APT_B201 = "11111111-1111-4111-8111-111111111201"
RESIDENT_1_ID = "aaaa1111-1111-4111-8111-111111111111"
RESIDENT_2_ID = "bbbb2222-2222-4222-8222-222222222222"
ADMIN_ID = "cccc3333-3333-4333-8333-333333333333"
SECURITY_ID = "dddd4444-4444-4444-8444-444444444444"
TECHNICIAN_ID = "eeee5555-5555-4555-8555-555555555555"
TECH_RECORD_ID = "ffff6666-6666-4666-8666-666666666666"
VENDOR_1_ID = "33333333-3333-4333-8333-333333333101"
VENDOR_2_ID = "33333333-3333-4333-8333-333333333102"
FACILITY_TENNIS_ID = "22222222-2222-4222-8222-222222222102"
GROUP_ORDER_1_ID = "44444444-4444-4444-8444-444444444101"
CAT_PRODUCE_ID = "55555555-5555-4555-8555-555555555101"
CAT_BAKERY_ID = "55555555-5555-4555-8555-555555555102"
PROD_TOMATOES_ID = "66666666-6666-4666-8666-666666666101"
PROD_BREAD_ID = "66666666-6666-4666-8666-666666666102"


@dataclass
class InMemoryTestRepository:
    """Deterministic in-memory repository used strictly for isolated unit/API tests."""

    profiles: dict[str, CurrentUserResponse] = field(default_factory=dict)
    staff_invitations: list[StaffInviteResponse] = field(default_factory=list)
    apartments: dict[str, ApartmentSummary] = field(default_factory=dict)
    complaints: list[ComplaintResponse] = field(default_factory=list)
    technicians: list[TechnicianResponse] = field(default_factory=list)
    work_orders: list[WorkOrderResponse] = field(default_factory=list)
    visitors: list[VisitorResponse] = field(default_factory=list)
    visitor_logs: list[VisitorEntryLogResponse] = field(default_factory=list)
    grocery_requests: list[GroceryRequestResponse] = field(default_factory=list)
    vendors: list[VendorResponse] = field(default_factory=list)
    vendor_quotes: list[VendorQuoteResponse] = field(default_factory=list)
    group_orders: list[GroupOrderResponse] = field(default_factory=list)
    facilities: list[FacilityResponse] = field(default_factory=list)
    bookings: list[BookingResponse] = field(default_factory=list)
    notifications: list[NotificationResponse] = field(default_factory=list)
    audit_logs: list[AuditLogResponse] = field(default_factory=list)
    agent_logs: list[AgentExecutionSummary] = field(default_factory=list)
    idempotency_records: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    booking_reminders_sent: set[str] = field(default_factory=set)
    family_members: list[FamilyMemberResponse] = field(default_factory=list)
    community_notices: list[CommunityNoticeResponse] = field(default_factory=list)
    community_events: list[CommunityEventResponse] = field(default_factory=list)
    community_contacts: list[CommunityContactResponse] = field(default_factory=list)
    deliveries: list[DeliveryResponse] = field(default_factory=list)
    security_alerts: list[SecurityAlertResponse] = field(default_factory=list)
    grocery_categories: list[GroceryCategoryResponse] = field(default_factory=list)
    grocery_products: list[GroceryProductResponse] = field(default_factory=list)
    shopping_carts: dict[str, dict[str, float]] = field(default_factory=dict)
    grocery_orders: list[GroceryOrderResponse] = field(default_factory=list)
    group_campaigns: list[GroupCampaignResponse] = field(default_factory=list)
    notification_preferences: dict[str, NotificationPreferenceResponse] = field(default_factory=dict)
    ai_agents: list[AIAgentResponse] = field(default_factory=list)
    agent_executions: list[AgentExecutionRecordResponse] = field(default_factory=list)
    workflow_definitions: list[WorkflowDefinitionResponse] = field(default_factory=list)
    workflow_executions: list[WorkflowExecutionResponse] = field(default_factory=list)
    approval_requests: list[ApprovalRequestResponse] = field(default_factory=list)

    def get_user_profile(
        self,
        user_id: str,
        email: str | None,
        access_token: str | None = None,
        email_verified: bool | None = None,
    ) -> CurrentUserResponse | None:
        profile = self.profiles.get(user_id)
        if profile is None:
            return None
        updates: dict[str, Any] = {}
        if email:
            updates["email"] = email
        if email_verified is True and not profile.email_verified:
            updates["email_verified"] = True
        if updates:
            profile = profile.model_copy(update=updates)
            self.profiles[user_id] = profile
        return profile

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
        inv = None
        if email:
            now = datetime.now(timezone.utc)
            for idx, item in enumerate(self.staff_invitations):
                if (
                    item.email.lower() == email.strip().lower()
                    and item.status == "invited"
                    and item.expires_at > now
                ):
                    inv = item
                    self.staff_invitations[idx] = item.model_copy(update={"status": "registered"})
                    break

        target_role = inv.invited_role if inv else UserRole.RESIDENT
        target_status = AccountStatus.PENDING if inv else AccountStatus.ACTIVE
        resolved_name = (
            (display_name or "").strip()[:100]
            or (inv.display_name.strip()[:100] if inv and inv.display_name else "")
            or (email.split("@")[0].strip()[:100] if email and "@" in email else "")
            or "Nestly User"
        )
        created = CurrentUserResponse(
            id=user_id,
            email=email,
            role=target_role,
            status=target_status,
            email_verified=email_verified,
            profile_completed=inv is None,
            invited_role=inv.invited_role if inv else None,
            skills=list(inv.skills) if inv and target_role == UserRole.MAINTENANCE else [],
            display_name=resolved_name,
            avatar_url=avatar_url.strip() if avatar_url and avatar_url.strip() else None,
            created_at=datetime.now(timezone.utc),
            apartments=[],
        )
        self.profiles[user_id] = created
        if inv and target_role == UserRole.MAINTENANCE:
            self.technicians.append(
                TechnicianResponse(
                    id=str(uuid4()),
                    profile_id=user_id,
                    display_name=resolved_name,
                    skills=list(inv.skills),
                    availability_status="available",
                    active=False,
                )
            )
        return created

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
        profile = self.profiles.get(user_id)
        if profile is None:
            return None
        updates: dict[str, Any] = {}
        if display_name is not None:
            updates["display_name"] = display_name.strip()
        if phone is not None:
            updates["phone"] = phone.strip() or None
        if avatar_url is not None:
            updates["avatar_url"] = avatar_url.strip() or None
        final_name = str(updates.get("display_name", profile.display_name)).strip()
        final_phone = updates["phone"] if "phone" in updates else profile.phone
        if len(final_name) >= 2 and bool((final_phone or "").strip()):
            updates["profile_completed"] = True
        if profile.role == UserRole.MAINTENANCE and skills is not None:
            clean_skills = [s.strip().lower() for s in skills if s.strip()]
            updates["skills"] = clean_skills
            for idx, tech in enumerate(self.technicians):
                if tech.profile_id == user_id:
                    self.technicians[idx] = tech.model_copy(update={"skills": clean_skills})
                    break
        updated = profile.model_copy(update=updates)
        self.profiles[user_id] = updated
        return updated

    def list_all_users(
        self, access_token: str | None = None
    ) -> list[CurrentUserResponse]:
        return list(self.profiles.values())

    def list_staff_invitations(
        self, access_token: str | None = None
    ) -> list[StaffInviteResponse]:
        return list(self.staff_invitations)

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
        normalized = email.strip().lower()
        if any((p.email or "").lower() == normalized for p in self.profiles.values()):
            raise ApiError(
                status_code=409,
                detail="An account with this email already exists.",
                error_code="USER_ALREADY_EXISTS",
            )
        for idx, item in enumerate(self.staff_invitations):
            if item.email.lower() == normalized and item.status == "invited":
                self.staff_invitations[idx] = item.model_copy(update={"status": "revoked"})
        now = datetime.now(timezone.utc)
        inv = StaffInviteResponse(
            id=str(uuid4()),
            email=normalized,
            invited_role=role,
            display_name=display_name.strip() if display_name else None,
            skills=[s.strip().lower() for s in (skills or []) if s.strip()],
            invited_by=invited_by,
            status="invited",
            email_sent=True,
            note="Test invitation created.",
            expires_at=now + timedelta(days=7),
            created_at=now,
        )
        self.staff_invitations.insert(0, inv)
        return inv

    def revoke_staff_invitation(
        self, invitation_id: str, access_token: str | None = None
    ) -> bool:
        for idx, item in enumerate(self.staff_invitations):
            if item.id == invitation_id:
                self.staff_invitations[idx] = item.model_copy(update={"status": "revoked"})
                return True
        return False

    def update_user_status(
        self,
        user_id: str,
        new_status: AccountStatus,
        reason: str | None,
        reviewed_by: str,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        profile = self.profiles.get(user_id)
        if profile is None:
            return None
        updated = profile.model_copy(
            update={
                "status": new_status,
                "status_reason": reason.strip() if reason and reason.strip() else None,
            }
        )
        self.profiles[user_id] = updated
        if updated.role == UserRole.MAINTENANCE:
            found = False
            for idx, tech in enumerate(self.technicians):
                if tech.profile_id == user_id:
                    self.technicians[idx] = tech.model_copy(
                        update={"active": new_status == AccountStatus.ACTIVE}
                    )
                    found = True
                    break
            if not found and new_status == AccountStatus.ACTIVE:
                self.technicians.append(
                    TechnicianResponse(
                        id=str(uuid4()),
                        profile_id=user_id,
                        display_name=updated.display_name,
                        skills=list(updated.skills),
                        availability_status="available",
                        active=True,
                    )
                )
        return updated

    def update_user_role(
        self,
        user_id: str,
        new_role: UserRole,
        skills: list[str] | None,
        reviewed_by: str,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        profile = self.profiles.get(user_id)
        if profile is None:
            return None
        clean_skills = (
            [s.strip().lower() for s in skills if s.strip()]
            if skills is not None
            else profile.skills
        )
        updated = profile.model_copy(update={"role": new_role, "skills": clean_skills})
        self.profiles[user_id] = updated
        if new_role == UserRole.MAINTENANCE:
            found = False
            for idx, tech in enumerate(self.technicians):
                if tech.profile_id == user_id:
                    self.technicians[idx] = tech.model_copy(
                        update={
                            "skills": clean_skills,
                            "active": updated.status == AccountStatus.ACTIVE,
                        }
                    )
                    found = True
                    break
            if not found:
                self.technicians.append(
                    TechnicianResponse(
                        id=str(uuid4()),
                        profile_id=user_id,
                        display_name=updated.display_name,
                        skills=clean_skills,
                        availability_status="available",
                        active=updated.status == AccountStatus.ACTIVE,
                    )
                )
        elif profile.role == UserRole.MAINTENANCE:
            for idx, tech in enumerate(self.technicians):
                if tech.profile_id == user_id:
                    self.technicians[idx] = tech.model_copy(update={"active": False})
                    break
        return updated

    def list_apartments(
        self, resident_id: str | None = None, access_token: str | None = None
    ) -> list[ApartmentRecord]:
        if resident_id is None:
            return [
                ApartmentRecord(
                    id=a.id,
                    block=a.block,
                    unit_number=a.unit_number,
                    floor_number=a.floor_number,
                    status=a.status,
                )
                for a in self.apartments.values()
            ]
        profile = self.profiles.get(resident_id)
        if not profile:
            return []
        return [
            ApartmentRecord(
                id=a.id,
                block=a.block,
                unit_number=a.unit_number,
                floor_number=a.floor_number,
                status=a.status,
            )
            for a in profile.apartments
        ]

    def list_available_apartments(
        self, access_token: str | None = None
    ) -> list[ApartmentRecord]:
        occupied_ids = {
            apt.id
            for profile in self.profiles.values()
            for apt in profile.apartments
        }
        return [
            ApartmentRecord(
                id=a.id,
                block=a.block,
                unit_number=a.unit_number,
                floor_number=a.floor_number,
                status=a.status,
            )
            for a in self.apartments.values()
            if a.id not in occupied_ids and a.status != "maintenance"
        ]

    def list_residents(
        self, access_token: str | None = None
    ) -> list[CurrentUserResponse]:
        return [
            p
            for p in self.profiles.values()
            if p.role == UserRole.RESIDENT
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
        apt = self.apartments.get(apartment_id)
        if apt is None:
            raise ApiError(
                status_code=404,
                detail="Selected apartment unit was not found.",
                error_code="APARTMENT_NOT_FOUND",
            )
        profile = self.profiles.get(user_id)
        if profile is None:
            raise ApiError(
                status_code=404,
                detail="User profile not found.",
                error_code="PROFILE_NOT_FOUND",
            )
        if any(existing.id == apartment_id for existing in profile.apartments):
            return profile
        occupied_by_other = any(
            existing.id == apartment_id
            for uid, p in self.profiles.items()
            if uid != user_id
            for existing in p.apartments
        )
        if require_unassigned and occupied_by_other:
            raise ApiError(
                status_code=409,
                detail="This apartment is already assigned to another resident. Ask a community admin to add you to the unit.",
                error_code="APARTMENT_ALREADY_OCCUPIED",
            )
        new_status = "occupied" if apt.status == "vacant" else apt.status
        updated_apt = apt.model_copy(update={"status": new_status, "relationship": relationship})
        self.apartments[apartment_id] = updated_apt
        updated_profile = profile.model_copy(
            update={
                "email": email or profile.email,
                "apartments": [*profile.apartments, updated_apt],
            }
        )
        self.profiles[user_id] = updated_profile
        return updated_profile

    def is_active_resident_of(
        self, user_id: str, apartment_id: str, access_token: str | None = None
    ) -> bool:
        profile = self.profiles.get(user_id)
        return bool(profile and any(apt.id == apartment_id for apt in profile.apartments))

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
        now = datetime.now(timezone.utc)
        apt = self.apartments.get(apartment_id)
        label = f"Block {apt.block} · {apt.unit_number}" if apt else None
        record = ComplaintResponse(
            id=str(uuid4()),
            resident_id=resident_id,
            apartment_id=apartment_id,
            apartment_label=label,
            category=category,
            description=description,
            priority=priority,
            ai_suggested_priority=None,
            status=ComplaintStatus.SUBMITTED,
            image_urls=list(image_urls or []),
            created_at=now,
            updated_at=now,
        )
        self.complaints.insert(0, record)
        return record

    def list_complaints(
        self,
        resident_id: str | None,
        complaint_status: ComplaintStatus | None,
        category: ComplaintCategory | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[ComplaintResponse], int]:
        filtered = self.complaints
        if resident_id is not None:
            filtered = [c for c in filtered if c.resident_id == resident_id]
        if complaint_status is not None:
            filtered = [c for c in filtered if c.status == complaint_status]
        if category is not None:
            filtered = [c for c in filtered if c.category == category]
        return filtered[offset : offset + limit], len(filtered)

    def get_complaint_by_id(
        self, complaint_id: str, access_token: str | None = None
    ) -> ComplaintResponse | None:
        return next((c for c in self.complaints if c.id == complaint_id), None)

    def update_complaint(
        self,
        complaint_id: str,
        complaint_status: ComplaintStatus | None,
        priority: ComplaintPriority | None,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        for idx, comp in enumerate(self.complaints):
            if comp.id == complaint_id:
                updates = {"updated_at": datetime.now(timezone.utc)}
                if complaint_status is not None:
                    updates["status"] = complaint_status
                if priority is not None:
                    updates["priority"] = priority
                updated = comp.model_copy(update=updates)
                self.complaints[idx] = updated
                return updated
        return None

    def list_technicians(self, access_token: str | None = None) -> list[TechnicianResponse]:
        return [t for t in self.technicians if t.active]

    def get_technician_by_id(
        self, technician_id: str, access_token: str | None = None
    ) -> TechnicianResponse | None:
        return next((t for t in self.technicians if t.id == technician_id), None)

    def get_technician_by_profile_id(
        self, profile_id: str, access_token: str | None = None
    ) -> TechnicianResponse | None:
        return next((t for t in self.technicians if t.profile_id == profile_id), None)

    def create_work_order(
        self,
        complaint_id: str,
        technician_id: str,
        assigned_by: str,
        access_token: str | None = None,
    ) -> WorkOrderResponse:
        if any(
            w.complaint_id == complaint_id
            and w.status in (WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS)
            for w in self.work_orders
        ):
            raise ApiError(
                status_code=409,
                detail="An active work order already exists for this complaint.",
                error_code="DUPLICATE_WORK_ORDER",
            )
        comp = self.get_complaint_by_id(complaint_id)
        tech = self.get_technician_by_id(technician_id)
        wo = WorkOrderResponse(
            id=str(uuid4()),
            complaint_id=complaint_id,
            technician_id=technician_id,
            technician_name=tech.display_name if tech else None,
            assigned_by=assigned_by,
            status=WorkOrderStatus.ASSIGNED,
            assigned_at=datetime.now(timezone.utc),
            complaint_description=comp.description if comp else None,
            complaint_category=comp.category if comp else None,
            apartment_label=comp.apartment_label if comp else None,
        )
        self.work_orders.insert(0, wo)
        self.update_complaint(complaint_id, ComplaintStatus.ASSIGNED, None)
        return wo

    def list_work_orders(
        self,
        technician_id: str | None,
        work_status: WorkOrderStatus | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[WorkOrderResponse], int]:
        filtered = self.work_orders
        if technician_id is not None:
            filtered = [w for w in filtered if w.technician_id == technician_id]
        if work_status is not None:
            filtered = [w for w in filtered if w.status == work_status]
        return filtered[offset : offset + limit], len(filtered)

    def get_work_order_by_id(
        self, work_order_id: str, access_token: str | None = None
    ) -> WorkOrderResponse | None:
        return next((w for w in self.work_orders if w.id == work_order_id), None)

    def update_work_order_status(
        self,
        work_order_id: str,
        new_status: WorkOrderStatus,
        resolution_note: str | None,
        access_token: str | None = None,
    ) -> WorkOrderResponse | None:
        for idx, wo in enumerate(self.work_orders):
            if wo.id == work_order_id:
                updates: dict = {"status": new_status}
                if resolution_note is not None:
                    updates["resolution_note"] = resolution_note
                if new_status in (WorkOrderStatus.RESOLVED, WorkOrderStatus.CLOSED):
                    updates["resolved_at"] = datetime.now(timezone.utc)
                updated = wo.model_copy(update=updates)
                self.work_orders[idx] = updated
                return updated
        return None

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
        now = datetime.now(timezone.utc)
        apt = self.apartments.get(host_apartment_id)
        v = VisitorResponse(
            id=str(uuid4()),
            host_apartment_id=host_apartment_id,
            apartment_label=f"Block {apt.block} · {apt.unit_number}" if apt else None,
            visitor_name=visitor_name,
            mobile_number=mobile_number,
            visitor_category=visitor_category,
            resident_name=resident_name,
            purpose=purpose,
            vehicle_number=vehicle_number,
            photo_url=photo_url,
            entry_reference=entry_reference,
            expected_at=expected_at,
            expiry_at=expiry_at,
            status=VisitorStatus.PENDING,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        self.visitors.insert(0, v)
        return v

    def list_visitors(
        self,
        host_apartment_ids: list[str] | None,
        visitor_status: VisitorStatus | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[VisitorResponse], int]:
        filtered = self.visitors
        if host_apartment_ids is not None:
            filtered = [v for v in filtered if v.host_apartment_id in host_apartment_ids]
        if visitor_status is not None:
            filtered = [v for v in filtered if v.status == visitor_status]
        return filtered[offset : offset + limit], len(filtered)

    def get_visitor_by_id(
        self, visitor_id: str, access_token: str | None = None
    ) -> VisitorResponse | None:
        return next((v for v in self.visitors if v.id == visitor_id), None)

    def record_visitor_approval(
        self,
        visitor_id: str,
        resident_id: str,
        decision: ApprovalDecision,
        expires_at: datetime,
        note: str | None,
        access_token: str | None = None,
    ) -> VisitorResponse:
        new_status = (
            VisitorStatus.APPROVED
            if decision == ApprovalDecision.APPROVED
            else VisitorStatus.REJECTED
        )
        for idx, v in enumerate(self.visitors):
            if v.id == visitor_id:
                updated = v.model_copy(
                    update={"status": new_status, "updated_at": datetime.now(timezone.utc)}
                )
                self.visitors[idx] = updated
                return updated
        raise ApiError(status_code=404, detail="Visitor not found.", error_code="VISITOR_NOT_FOUND")

    def record_visitor_gate_event(
        self,
        visitor_id: str,
        guard_profile_id: str,
        event_type: str,
        new_visitor_status: VisitorStatus,
        access_token: str | None = None,
    ) -> VisitorEntryLogResponse:
        now = datetime.now(timezone.utc)
        matched_v: VisitorResponse | None = None
        for idx, v in enumerate(self.visitors):
            if v.id == visitor_id:
                updates: dict[str, Any] = {"status": new_visitor_status}
                if new_visitor_status == VisitorStatus.CHECKED_IN:
                    updates["checked_in_at"] = now
                elif new_visitor_status == VisitorStatus.CHECKED_OUT:
                    updates["checked_out_at"] = now
                matched_v = v.model_copy(update=updates)
                self.visitors[idx] = matched_v
        log = VisitorEntryLogResponse(
            id=str(uuid4()),
            visitor_id=visitor_id,
            visitor_name=matched_v.visitor_name if matched_v else None,
            apartment_label=matched_v.apartment_label if matched_v else None,
            entry_reference=matched_v.entry_reference if matched_v else None,
            guard_profile_id=guard_profile_id,
            event_type=event_type,
            event_at=now,
        )
        self.visitor_logs.insert(0, log)
        return log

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
        now = datetime.now(timezone.utc)
        apt = self.apartments.get(apartment_id)
        item = GroceryRequestResponse(
            id=str(uuid4()),
            resident_id=resident_id,
            apartment_id=apartment_id,
            apartment_label=f"Block {apt.block} · {apt.unit_number}" if apt else None,
            product=product,
            quantity=quantity,
            unit=unit,
            requested_for=requested_for,
            status=GroceryRequestStatus.OPEN,
            created_at=now,
            updated_at=now,
        )
        self.grocery_requests.insert(0, item)
        return item

    def list_grocery_requests(
        self,
        resident_id: str | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[GroceryRequestResponse], int]:
        filtered = self.grocery_requests
        if resident_id is not None:
            filtered = [g for g in filtered if g.resident_id == resident_id]
        return filtered[offset : offset + limit], len(filtered)

    def list_vendors(self, access_token: str | None = None) -> list[VendorResponse]:
        return [v for v in self.vendors if v.active]

    def list_vendor_quotes(
        self, vendor_id: str, access_token: str | None = None
    ) -> list[VendorQuoteResponse]:
        return [q for q in self.vendor_quotes if q.vendor_id == vendor_id]

    def list_group_orders(
        self, resident_id: str | None, access_token: str | None = None
    ) -> list[GroupOrderResponse]:
        if resident_id is None:
            return self.group_orders
        return [
            o
            for o in self.group_orders
            if any(p.resident_id == resident_id for p in o.participants)
        ]

    def get_group_order_by_id(
        self, order_id: str, access_token: str | None = None
    ) -> GroupOrderResponse | None:
        return next((o for o in self.group_orders if o.id == order_id), None)

    def record_group_order_decision(
        self,
        order_id: str,
        resident_id: str,
        decision: ParticipantApprovalDecision,
        access_token: str | None = None,
    ) -> GroupOrderResponse:
        for idx, order in enumerate(self.group_orders):
            if order.id == order_id:
                new_parts = []
                for part in order.participants:
                    if part.resident_id == resident_id:
                        new_parts.append(
                            part.model_copy(
                                update={
                                    "approval_status": decision.value,
                                    "approved_at": datetime.now(timezone.utc),
                                }
                            )
                        )
                    else:
                        new_parts.append(part)
                statuses = {p.approval_status for p in new_parts}
                approval_status = order.approval_status
                order_status = order.order_status
                if "rejected" in statuses:
                    approval_status = "rejected"
                elif statuses == {"approved"}:
                    approval_status = "approved"
                    order_status = "placed"
                updated = order.model_copy(
                    update={
                        "participants": new_parts,
                        "approval_status": approval_status,
                        "order_status": order_status,
                    }
                )
                self.group_orders[idx] = updated
                return updated
        raise ApiError(status_code=404, detail="Order not found.", error_code="GROUP_ORDER_NOT_FOUND")

    def list_facilities(
        self, include_inactive: bool = False, access_token: str | None = None
    ) -> list[FacilityResponse]:
        if include_inactive:
            return list(self.facilities)
        return [f for f in self.facilities if f.active]

    def create_facility(
        self, payload: FacilityCreate, access_token: str | None = None
    ) -> FacilityResponse:
        fac = FacilityResponse(
            id=str(uuid4()),
            name=payload.name.strip(),
            category=payload.category.strip().lower(),
            description=payload.description.strip(),
            location=payload.location.strip(),
            image_urls=payload.image_urls,
            capacity=payload.capacity,
            opening_hours=payload.opening_hours,
            booking_duration_minutes=payload.booking_duration_minutes,
            booking_charge=payload.booking_charge,
            booking_rules=payload.booking_rules.strip(),
            requires_approval=payload.requires_approval,
            max_advance_days=payload.max_advance_days,
            min_cancel_hours=payload.min_cancel_hours,
            blocked_dates=payload.blocked_dates,
            active=payload.active,
        )
        self.facilities.append(fac)
        return fac

    def update_facility(
        self,
        facility_id: str,
        payload: FacilityUpdate,
        access_token: str | None = None,
    ) -> FacilityResponse | None:
        updates = payload.model_dump(exclude_none=True)
        for idx, fac in enumerate(self.facilities):
            if fac.id == facility_id:
                updated = fac.model_copy(update=updates)
                self.facilities[idx] = updated
                return updated
        return None

    def get_facility_by_id(
        self, facility_id: str, access_token: str | None = None
    ) -> FacilityResponse | None:
        return next((f for f in self.facilities if f.id == facility_id), None)

    def list_confirmed_bookings_for_window(
        self,
        facility_id: str,
        window_start: datetime,
        window_end: datetime,
        access_token: str | None = None,
    ) -> list[BookingResponse]:
        return [
            b
            for b in self.bookings
            if b.facility_id == facility_id
            and b.status in (BookingStatus.CONFIRMED, BookingStatus.PENDING_APPROVAL)
            and b.start_at < window_end
            and b.end_at > window_start
        ]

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
        fac = self.get_facility_by_id(facility_id)
        booking = BookingResponse(
            id=str(uuid4()),
            facility_id=facility_id,
            facility_name=fac.name if fac else None,
            resident_id=resident_id,
            start_at=start_at,
            end_at=end_at,
            participants_count=participants_count,
            purpose=purpose,
            booking_reference=booking_reference,
            status=initial_status,
            created_at=datetime.now(timezone.utc),
        )
        self.bookings.insert(0, booking)
        return booking

    def review_booking(
        self,
        booking_id: str,
        new_status: BookingStatus,
        reviewed_by: str,
        approval_note: str | None,
        access_token: str | None = None,
    ) -> BookingResponse | None:
        for idx, b in enumerate(self.bookings):
            if b.id == booking_id:
                updated = b.model_copy(
                    update={"status": new_status, "approval_note": approval_note}
                )
                self.bookings[idx] = updated
                return updated
        return None

    def list_bookings(
        self,
        resident_id: str | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[BookingResponse], int]:
        filtered = self.bookings
        if resident_id is not None:
            filtered = [b for b in filtered if b.resident_id == resident_id]
        return filtered[offset : offset + limit], len(filtered)

    def get_booking_by_id(
        self, booking_id: str, access_token: str | None = None
    ) -> BookingResponse | None:
        return next((b for b in self.bookings if b.id == booking_id), None)

    def cancel_booking(
        self, booking_id: str, access_token: str | None = None
    ) -> BookingResponse | None:
        for idx, b in enumerate(self.bookings):
            if b.id == booking_id:
                updated = b.model_copy(update={"status": BookingStatus.CANCELLED})
                self.bookings[idx] = updated
                return updated
        return None

    def save_complaint_ai_suggestion(
        self,
        complaint_id: str,
        suggested_category: ComplaintCategory,
        suggested_priority: ComplaintPriority,
        confidence: float,
        reason: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        for idx, comp in enumerate(self.complaints):
            if comp.id == complaint_id:
                updated = comp.model_copy(
                    update={
                        "ai_suggested_category": suggested_category,
                        "ai_suggested_priority": suggested_priority,
                        "ai_confidence": confidence,
                        "ai_reason": reason,
                        "updated_at": datetime.now(timezone.utc),
                    }
                )
                self.complaints[idx] = updated
                return updated
        return None

    def confirm_complaint_resolution(
        self,
        complaint_id: str,
        confirmed_by: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        now = datetime.now(timezone.utc)
        for idx, comp in enumerate(self.complaints):
            if comp.id == complaint_id:
                updated = comp.model_copy(
                    update={
                        "status": ComplaintStatus.CLOSED,
                        "resolution_confirmed_by": confirmed_by,
                        "resolution_confirmed_at": now,
                        "updated_at": now,
                    }
                )
                self.complaints[idx] = updated
                return updated
        return None

    def list_resident_ids_for_apartment(
        self, apartment_id: str, access_token: str | None = None
    ) -> list[str]:
        return [
            uid
            for uid, profile in self.profiles.items()
            if any(apt.id == apartment_id for apt in profile.apartments)
        ]

    def list_all_vendor_quotes(
        self, product_query: str | None = None, access_token: str | None = None
    ) -> list[VendorQuoteResponse]:
        if not product_query:
            return list(self.vendor_quotes)
        needle = product_query.strip().lower()
        return [q for q in self.vendor_quotes if needle in q.product.lower()]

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
        now = datetime.now(timezone.utc)
        vendor = next((v for v in self.vendors if v.id == vendor_id), None)
        total_estimate = round(total_quantity * unit_price, 2)
        order = GroupOrderResponse(
            id=str(uuid4()),
            proposal_status="open_for_approval",
            vendor_id=vendor_id,
            vendor_name=vendor.name if vendor else None,
            total_estimate=total_estimate,
            approval_status="pending",
            order_status="pending",
            source_type=source_type,
            expires_at=expires_at,
            created_at=now,
            items=[
                GroupOrderItemResponse(
                    id=str(uuid4()),
                    product=product,
                    quantity=total_quantity,
                    unit=unit,
                    unit_price=unit_price,
                    line_total=total_estimate,
                )
            ],
            participants=[
                OrderParticipantResponse(
                    id=str(uuid4()),
                    resident_id=s["resident_id"],
                    quantity_share=s["quantity_share"],
                    amount_share=s["amount_share"],
                    approval_status="pending",
                )
                for s in shares
            ],
        )
        self.group_orders.insert(0, order)
        for idx, req in enumerate(self.grocery_requests):
            if req.id in request_ids:
                self.grocery_requests[idx] = req.model_copy(
                    update={"status": GroceryRequestStatus.AGGREGATED}
                )
        return order

    def update_group_order_status(
        self, order_id: str, order_status: str, access_token: str | None = None
    ) -> GroupOrderResponse | None:
        for idx, order in enumerate(self.group_orders):
            if order.id == order_id:
                updated = order.model_copy(update={"order_status": order_status})
                self.group_orders[idx] = updated
                return updated
        return None

    def update_group_order_price_invalidate_approvals(
        self,
        order_id: str,
        new_total_estimate: float,
        price_snapshot_hash: str,
        access_token: str | None = None,
    ) -> GroupOrderResponse | None:
        for idx, order in enumerate(self.group_orders):
            if order.id == order_id:
                reset_parts = [
                    p.model_copy(update={"approval_status": "pending", "approved_at": None})
                    for p in order.participants
                ]
                updated = order.model_copy(
                    update={
                        "total_estimate": new_total_estimate,
                        "approval_status": "pending",
                        "order_status": "pending",
                        "participants": reset_parts,
                    }
                )
                self.group_orders[idx] = updated
                return updated
        return None

    def mark_booking_reminder_sent(
        self, booking_id: str, access_token: str | None = None
    ) -> None:
        self.booking_reminders_sent.add(booking_id)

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
        notif = NotificationResponse(
            id=str(uuid4()),
            recipient_id=recipient_id,
            channel=channel,
            event_type=event_type,
            category=category,
            priority=priority,
            deep_link=deep_link,
            dedupe_key=dedupe_key,
            title=title,
            body=body,
            delivery_status=delivery_status,
            safe_error_details=safe_error_details,
            sent_at=datetime.now(timezone.utc),
            read_at=None,
        )
        self.notifications.insert(0, notif)
        return notif

    def notification_exists_by_dedupe_key(
        self, recipient_id: str, dedupe_key: str, access_token: str | None = None
    ) -> bool:
        return any(
            n.recipient_id == recipient_id and n.dedupe_key == dedupe_key
            for n in self.notifications
        )

    def list_notifications(
        self, recipient_id: str, limit: int = 30, access_token: str | None = None
    ) -> list[NotificationResponse]:
        return [n for n in self.notifications if n.recipient_id == recipient_id][:limit]

    def mark_notification_read(
        self, notification_id: str, recipient_id: str, access_token: str | None = None
    ) -> NotificationResponse | None:
        for idx, n in enumerate(self.notifications):
            if n.id == notification_id and n.recipient_id == recipient_id:
                updated = n.model_copy(update={"read_at": datetime.now(timezone.utc)})
                self.notifications[idx] = updated
                return updated
        return None

    def mark_all_notifications_read(
        self, recipient_id: str, access_token: str | None = None
    ) -> int:
        count = 0
        now = datetime.now(timezone.utc)
        for idx, n in enumerate(self.notifications):
            if n.recipient_id == recipient_id and n.read_at is None:
                self.notifications[idx] = n.model_copy(update={"read_at": now})
                count += 1
        return count

    def get_notification_preferences(
        self, user_id: str, access_token: str | None = None
    ) -> NotificationPreferenceResponse:
        return self.notification_preferences.get(
            user_id, NotificationPreferenceResponse(user_id=user_id)
        )

    def upsert_notification_preferences(
        self,
        user_id: str,
        payload: NotificationPreferenceUpdate,
        access_token: str | None = None,
    ) -> NotificationPreferenceResponse:
        cur = self.get_notification_preferences(user_id)
        updated = cur.model_copy(
            update={
                **payload.model_dump(exclude_none=True),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self.notification_preferences[user_id] = updated
        return updated

    def record_audit_log(
        self,
        actor_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        metadata: dict[str, Any] | None = None,
        access_token: str | None = None,
    ) -> AuditLogResponse:
        entry = AuditLogResponse(
            id=str(uuid4()),
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            timestamp=datetime.now(timezone.utc),
            metadata=metadata or {},
        )
        self.audit_logs.insert(0, entry)
        return entry

    def list_audit_logs(
        self, limit: int = 50, access_token: str | None = None
    ) -> list[AuditLogResponse]:
        return self.audit_logs[:limit]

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
        entry = AgentExecutionSummary(
            id=str(uuid4()),
            execution_id=execution_id,
            actor_id=actor_id,
            agent=agent,
            tool=tool,
            status=exec_status,
            input_summary=input_summary,
            safe_result_summary=safe_result_summary,
            error_code=error_code,
            started_at=started_at or now,
            finished_at=finished_at or now,
        )
        self.agent_logs.insert(0, entry)
        return entry

    def list_agent_logs(
        self,
        actor_id: str | None = None,
        execution_id: str | None = None,
        limit: int = 100,
        access_token: str | None = None,
    ) -> list[AgentExecutionSummary]:
        rows = self.agent_logs
        if actor_id is not None:
            rows = [r for r in rows if r.actor_id == actor_id]
        if execution_id is not None:
            rows = [r for r in rows if r.execution_id == execution_id]
        return rows[:limit]

    def get_idempotency_record(
        self, idempotency_key: str, actor_id: str, access_token: str | None = None
    ) -> dict[str, Any] | None:
        return self.idempotency_records.get((idempotency_key, actor_id))

    def save_idempotency_record(
        self,
        idempotency_key: str,
        actor_id: str,
        tool_name: str,
        result_json: dict[str, Any],
        access_token: str | None = None,
    ) -> None:
        self.idempotency_records[(idempotency_key, actor_id)] = result_json

    def list_family_members(
        self, resident_id: str, access_token: str | None = None
    ) -> list[FamilyMemberResponse]:
        return [m for m in self.family_members if m.resident_id == resident_id]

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
        m = FamilyMemberResponse(
            id=str(uuid4()),
            resident_id=resident_id,
            apartment_id=apartment_id,
            full_name=full_name,
            relationship=relationship,
            age=age,
            phone=phone,
            created_at=datetime.now(timezone.utc),
        )
        self.family_members.append(m)
        return m

    def delete_family_member(
        self, member_id: str, resident_id: str, access_token: str | None = None
    ) -> bool:
        for idx, m in enumerate(self.family_members):
            if m.id == member_id and m.resident_id == resident_id:
                del self.family_members[idx]
                return True
        return False

    def list_community_notices(
        self, access_token: str | None = None
    ) -> list[CommunityNoticeResponse]:
        return sorted(
            self.community_notices,
            key=lambda n: (not n.pinned, -n.created_at.timestamp()),
        )

    def create_community_notice(
        self,
        title: str,
        content: str,
        category: NoticeCategory,
        pinned: bool,
        published_by: str,
        access_token: str | None = None,
    ) -> CommunityNoticeResponse:
        notice = CommunityNoticeResponse(
            id=str(uuid4()),
            title=title,
            content=content,
            category=category,
            pinned=pinned,
            published_by=published_by,
            created_at=datetime.now(timezone.utc),
        )
        self.community_notices.insert(0, notice)
        return notice

    def list_community_events(
        self, access_token: str | None = None
    ) -> list[CommunityEventResponse]:
        return sorted(self.community_events, key=lambda e: e.event_date)

    def create_community_event(
        self,
        title: str,
        description: str,
        location: str,
        event_date: datetime,
        organizer: str,
        access_token: str | None = None,
    ) -> CommunityEventResponse:
        event = CommunityEventResponse(
            id=str(uuid4()),
            title=title,
            description=description,
            location=location,
            event_date=event_date,
            organizer=organizer,
            created_at=datetime.now(timezone.utc),
        )
        self.community_events.append(event)
        return event

    def list_community_contacts(
        self, access_token: str | None = None
    ) -> list[CommunityContactResponse]:
        return list(self.community_contacts)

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
        contact = CommunityContactResponse(
            id=str(uuid4()),
            name=name,
            role_title=role_title,
            department=department,
            phone=phone,
            email=email,
            availability=availability,
            is_emergency=is_emergency,
            created_at=datetime.now(timezone.utc),
        )
        self.community_contacts.append(contact)
        return contact

    def list_visitor_gate_logs(
        self, limit: int = 30, access_token: str | None = None
    ) -> list[VisitorEntryLogResponse]:
        return self.visitor_logs[:limit]

    def list_admin_ids(self, access_token: str | None = None) -> list[str]:
        return [
            uid for uid, p in self.profiles.items() if p.role == UserRole.ADMIN
        ]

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
        apt = self.apartments.get(apartment_id)
        d = DeliveryResponse(
            id=str(uuid4()),
            apartment_id=apartment_id,
            apartment_label=f"Block {apt.block} · {apt.unit_number}" if apt else None,
            resident_name=resident_name,
            delivery_type=delivery_type,
            vendor_or_carrier=vendor_or_carrier,
            courier_name=courier_name,
            courier_mobile=courier_mobile,
            tracking_reference=tracking_reference,
            notes=notes,
            status=DeliveryStatus.AT_GATE,
            recorded_by=recorded_by,
            received_at=datetime.now(timezone.utc),
        )
        self.deliveries.insert(0, d)
        return d

    def list_deliveries(
        self,
        apartment_ids: list[str] | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[DeliveryResponse]:
        rows = self.deliveries
        if apartment_ids is not None:
            rows = [d for d in rows if d.apartment_id in apartment_ids]
        return rows[:limit]

    def get_delivery_by_id(
        self, delivery_id: str, access_token: str | None = None
    ) -> DeliveryResponse | None:
        return next((d for d in self.deliveries if d.id == delivery_id), None)

    def update_delivery_status(
        self, delivery_id: str, new_status: DeliveryStatus, access_token: str | None = None
    ) -> DeliveryResponse | None:
        for idx, d in enumerate(self.deliveries):
            if d.id == delivery_id:
                updates: dict[str, Any] = {"status": new_status}
                if new_status == DeliveryStatus.COLLECTED:
                    updates["collected_at"] = datetime.now(timezone.utc)
                updated = d.model_copy(update=updates)
                self.deliveries[idx] = updated
                return updated
        return None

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
        a = SecurityAlertResponse(
            id=str(uuid4()),
            title=title,
            description=description,
            alert_type=alert_type,
            severity=severity,
            location=location,
            status=AlertStatus.OPEN,
            reported_by=reported_by,
            created_at=datetime.now(timezone.utc),
        )
        self.security_alerts.insert(0, a)
        return a

    def list_security_alerts(
        self, limit: int = 50, access_token: str | None = None
    ) -> list[SecurityAlertResponse]:
        return self.security_alerts[:limit]

    def get_security_alert_by_id(
        self, alert_id: str, access_token: str | None = None
    ) -> SecurityAlertResponse | None:
        return next((a for a in self.security_alerts if a.id == alert_id), None)

    def update_security_alert_status(
        self,
        alert_id: str,
        new_status: AlertStatus,
        resolved_by: str | None,
        access_token: str | None = None,
    ) -> SecurityAlertResponse | None:
        for idx, a in enumerate(self.security_alerts):
            if a.id == alert_id:
                updates: dict[str, Any] = {"status": new_status}
                if new_status == AlertStatus.RESOLVED:
                    updates["resolved_by"] = resolved_by
                    updates["resolved_at"] = datetime.now(timezone.utc)
                updated = a.model_copy(update=updates)
                self.security_alerts[idx] = updated
                return updated
        return None

    def list_resident_ids(self, access_token: str | None = None) -> list[str]:
        return [uid for uid, p in self.profiles.items() if p.role == UserRole.RESIDENT]

    def list_grocery_categories(
        self, access_token: str | None = None
    ) -> list[GroceryCategoryResponse]:
        return sorted(self.grocery_categories, key=lambda c: c.sort_order)

    def get_grocery_category_by_id(
        self, category_id: str, access_token: str | None = None
    ) -> GroceryCategoryResponse | None:
        return next((c for c in self.grocery_categories if c.id == category_id), None)

    def list_grocery_products(
        self,
        category_id: str | None = None,
        include_inactive: bool = False,
        access_token: str | None = None,
    ) -> list[GroceryProductResponse]:
        rows = self.grocery_products
        if category_id:
            rows = [p for p in rows if p.category_id == category_id]
        if not include_inactive:
            rows = [p for p in rows if p.active]
        return list(rows)

    def get_grocery_product_by_id(
        self, product_id: str, access_token: str | None = None
    ) -> GroceryProductResponse | None:
        return next((p for p in self.grocery_products if p.id == product_id), None)

    def create_grocery_product(
        self, payload: GroceryProductCreate, access_token: str | None = None
    ) -> GroceryProductResponse:
        cat = self.get_grocery_category_by_id(str(payload.category_id))
        p = GroceryProductResponse(
            id=str(uuid4()),
            category_id=str(payload.category_id),
            category_slug=cat.slug if cat else None,
            category_name=cat.name if cat else None,
            name=payload.name,
            description=payload.description,
            unit=payload.unit,
            price=payload.price,
            bulk_price=payload.bulk_price,
            min_bulk_quantity=payload.min_bulk_quantity,
            stock_quantity=payload.stock_quantity,
            reserved_quantity=0.0,
            image_url=payload.image_url,
            active=payload.active,
        )
        self.grocery_products.append(p)
        return p

    def update_grocery_product(
        self, product_id: str, payload: GroceryProductUpdate, access_token: str | None = None
    ) -> GroceryProductResponse | None:
        for idx, p in enumerate(self.grocery_products):
            if p.id == product_id:
                updates = payload.model_dump(exclude_none=True)
                updated = p.model_copy(update=updates)
                self.grocery_products[idx] = updated
                return updated
        return None

    def list_cart_items(
        self, resident_id: str, access_token: str | None = None
    ) -> list[CartItemResponse]:
        bucket = self.shopping_carts.get(resident_id, {})
        items: list[CartItemResponse] = []
        for pid, qty in bucket.items():
            prod = self.get_grocery_product_by_id(pid)
            if not prod:
                continue
            items.append(
                CartItemResponse(
                    id=f"cart-{pid[:8]}",
                    product_id=pid,
                    product_name=prod.name,
                    unit=prod.unit,
                    unit_price=prod.price,
                    quantity=qty,
                    line_total=round(qty * prod.price, 2),
                    stock_quantity=prod.stock_quantity,
                    image_url=prod.image_url,
                )
            )
        return items

    def upsert_cart_item(
        self, resident_id: str, product_id: str, quantity: float, access_token: str | None = None
    ) -> CartItemResponse:
        bucket = self.shopping_carts.setdefault(resident_id, {})
        bucket[product_id] = quantity
        return next(it for it in self.list_cart_items(resident_id) if it.product_id == product_id)

    def remove_cart_item(
        self, resident_id: str, product_id: str, access_token: str | None = None
    ) -> bool:
        bucket = self.shopping_carts.get(resident_id, {})
        return bucket.pop(product_id, None) is not None

    def clear_cart(self, resident_id: str, access_token: str | None = None) -> None:
        self.shopping_carts.pop(resident_id, None)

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
        apt = self.apartments.get(apartment_id)
        order = GroceryOrderResponse(
            id=str(uuid4()),
            order_reference=f"GRO-TEST-{len(self.grocery_orders) + 1:04d}",
            resident_id=resident_id,
            apartment_id=apartment_id,
            apartment_label=f"Block {apt.block} · {apt.unit_number}" if apt else None,
            fulfillment_type=fulfillment_type,
            subtotal=subtotal,
            delivery_charge=delivery_charge,
            total_price=total_price,
            status=MarketplaceOrderStatus.ORDER_PLACED,
            notes=notes,
            created_at=datetime.now(timezone.utc),
            items=[
                GroceryOrderItemResponse(
                    id=str(uuid4()),
                    product_id=str(it["product_id"]),
                    product_name=it["product_name"],
                    unit=it["unit"],
                    quantity=it["quantity"],
                    unit_price=it["unit_price"],
                    line_total=it["line_total"],
                )
                for it in items
            ],
        )
        self.grocery_orders.insert(0, order)
        return order

    def list_grocery_orders(
        self, resident_id: str | None = None, access_token: str | None = None
    ) -> list[GroceryOrderResponse]:
        if resident_id:
            return [o for o in self.grocery_orders if o.resident_id == resident_id]
        return list(self.grocery_orders)

    def get_grocery_order_by_id(
        self, order_id: str, access_token: str | None = None
    ) -> GroceryOrderResponse | None:
        return next((o for o in self.grocery_orders if o.id == order_id), None)

    def update_grocery_order_status(
        self,
        order_id: str,
        new_status: MarketplaceOrderStatus,
        access_token: str | None = None,
    ) -> GroceryOrderResponse | None:
        for idx, o in enumerate(self.grocery_orders):
            if o.id == order_id:
                updated = o.model_copy(update={"status": new_status})
                self.grocery_orders[idx] = updated
                return updated
        return None

    def adjust_product_stock(
        self, product_id: str, delta: float, access_token: str | None = None
    ) -> None:
        for idx, p in enumerate(self.grocery_products):
            if p.id == product_id:
                self.grocery_products[idx] = p.model_copy(
                    update={"stock_quantity": max(0.0, round(p.stock_quantity + delta, 2))}
                )
                return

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
        now = datetime.now(timezone.utc)
        savings = (
            round(((unit_price - bulk_unit_price) / unit_price) * 100.0, 1)
            if unit_price > 0 and bulk_unit_price <= unit_price
            else 0.0
        )
        c = GroupCampaignResponse(
            id=str(uuid4()),
            campaign_reference=f"GRP-TEST-{len(self.group_campaigns) + 1:04d}",
            product_id=product_id,
            product_name=product_name,
            title=title,
            target_quantity=target_quantity,
            current_quantity=0.0,
            progress_percent=0.0,
            unit=unit,
            unit_price=unit_price,
            bulk_unit_price=bulk_unit_price,
            savings_percent=savings,
            status=CampaignStatus.OPEN,
            recommended_by_ai=recommended_by_ai,
            ai_rationale=ai_rationale,
            expires_at=now + timedelta(hours=expires_in_hours),
            created_at=now,
            participants=[],
        )
        self.group_campaigns.insert(0, c)
        return c

    def list_group_campaigns(
        self, access_token: str | None = None
    ) -> list[GroupCampaignResponse]:
        return list(self.group_campaigns)

    def get_group_campaign_by_id(
        self, campaign_id: str, access_token: str | None = None
    ) -> GroupCampaignResponse | None:
        return next((c for c in self.group_campaigns if c.id == campaign_id), None)

    def join_group_campaign(
        self,
        campaign_id: str,
        resident_id: str,
        quantity: float,
        estimated_cost: float,
        new_status: CampaignStatus,
        access_token: str | None = None,
    ) -> GroupCampaignResponse:
        for idx, c in enumerate(self.group_campaigns):
            if c.id == campaign_id:
                parts = [p for p in c.participants if p.resident_id != resident_id]
                parts.append(
                    GroupCampaignParticipantResponse(
                        id=str(uuid4()),
                        resident_id=resident_id,
                        quantity=quantity,
                        estimated_cost=estimated_cost,
                        approval_status="approved",
                        joined_at=datetime.now(timezone.utc),
                    )
                )
                total_qty = round(sum(p.quantity for p in parts), 2)
                resolved_status = new_status
                if resolved_status == CampaignStatus.OPEN and total_qty >= c.target_quantity:
                    resolved_status = CampaignStatus.TARGET_REACHED
                progress = min(100.0, round((total_qty / c.target_quantity) * 100.0, 1)) if c.target_quantity > 0 else 0.0
                updated = c.model_copy(
                    update={
                        "participants": parts,
                        "current_quantity": total_qty,
                        "progress_percent": progress,
                        "status": resolved_status,
                    }
                )
                self.group_campaigns[idx] = updated
                return updated
        raise ValueError("Campaign not found")

    def approve_group_campaign(
        self,
        campaign_id: str,
        approved_by: str,
        access_token: str | None = None,
    ) -> GroupCampaignResponse | None:
        for idx, c in enumerate(self.group_campaigns):
            if c.id == campaign_id:
                updated = c.model_copy(
                    update={
                        "status": CampaignStatus.ADMIN_APPROVED,
                        "approved_by": approved_by,
                        "approved_at": datetime.now(timezone.utc),
                    }
                )
                self.group_campaigns[idx] = updated
                return updated
        return None

    def update_group_campaign_status(
        self,
        campaign_id: str,
        new_status: CampaignStatus,
        access_token: str | None = None,
    ) -> GroupCampaignResponse | None:
        for idx, c in enumerate(self.group_campaigns):
            if c.id == campaign_id:
                updated = c.model_copy(update={"status": new_status})
                self.group_campaigns[idx] = updated
                return updated
        return None

    def list_ai_agents(
        self, access_token: str | None = None
    ) -> list[AIAgentResponse]:
        return list(self.ai_agents)

    def get_ai_agent(
        self, agent_key: str, access_token: str | None = None
    ) -> AIAgentResponse | None:
        return next((a for a in self.ai_agents if a.agent_key == agent_key), None)

    def set_ai_agent_enabled(
        self, agent_key: str, enabled: bool, access_token: str | None = None
    ) -> AIAgentResponse | None:
        for idx, a in enumerate(self.ai_agents):
            if a.agent_key == agent_key:
                updated = a.model_copy(update={"enabled": enabled, "updated_at": datetime.now(timezone.utc)})
                self.ai_agents[idx] = updated
                return updated
        return None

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
        rec = AgentExecutionRecordResponse(
            id=str(uuid4()),
            execution_id=execution_id,
            actor_id=actor_id,
            actor_role=actor_role,
            domain=domain,
            specialist_agent=specialist_agent,
            intent=intent,
            trigger_event=trigger_event,
            llm_mode=llm_mode,
            approval_state=approval_state,
            status=exec_status,
            summary=summary,
            duration_ms=duration_ms,
            started_at=started_at,
            finished_at=finished_at,
        )
        self.agent_executions.insert(0, rec)
        return rec

    def list_agent_executions(
        self,
        actor_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[AgentExecutionRecordResponse]:
        rows = self.agent_executions
        if actor_id:
            rows = [r for r in rows if r.actor_id == actor_id]
        return rows[:limit]

    def list_workflow_definitions(
        self, access_token: str | None = None
    ) -> list[WorkflowDefinitionResponse]:
        return list(self.workflow_definitions)

    def get_workflow_execution_by_idempotency(
        self, idempotency_key: str, access_token: str | None = None
    ) -> WorkflowExecutionResponse | None:
        return next(
            (w for w in self.workflow_executions if w.idempotency_key == idempotency_key),
            None,
        )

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
        now = datetime.now(timezone.utc)
        wf = WorkflowExecutionResponse(
            id=str(uuid4()),
            workflow_id=workflow_id,
            workflow_key=workflow_key,
            trigger_event=trigger_event,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            status=WorkflowStatus.RUNNING,
            retry_count=0,
            max_retries=max_retries,
            context=context,
            started_at=now,
            created_at=now,
            steps=[],
        )
        self.workflow_executions.insert(0, wf)
        return wf

    def update_workflow_execution(
        self,
        execution_id: str,
        new_status: WorkflowStatus,
        retry_count: int | None = None,
        error_message: str | None = None,
        finished: bool = False,
        access_token: str | None = None,
    ) -> WorkflowExecutionResponse | None:
        for idx, w in enumerate(self.workflow_executions):
            if w.id == execution_id:
                updates: dict[str, Any] = {
                    "status": new_status,
                    "error_message": error_message,
                }
                if retry_count is not None:
                    updates["retry_count"] = retry_count
                if finished:
                    updates["finished_at"] = datetime.now(timezone.utc)
                updated = w.model_copy(update=updates)
                self.workflow_executions[idx] = updated
                return updated
        return None

    def list_workflow_executions(
        self,
        actor_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[WorkflowExecutionResponse]:
        rows = self.workflow_executions
        if actor_id:
            rows = [w for w in rows if w.actor_id == actor_id]
        return rows[:limit]

    def get_workflow_execution_by_id(
        self, execution_id: str, access_token: str | None = None
    ) -> WorkflowExecutionResponse | None:
        return next((w for w in self.workflow_executions if w.id == execution_id), None)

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
        now = datetime.now(timezone.utc)
        st = WorkflowExecutionStepResponse(
            id=str(uuid4()),
            workflow_execution_id=workflow_execution_id,
            step_order=step_order,
            step_name=step_name,
            action_type=action_type,
            agent_key=agent_key,
            tool_name=tool_name,
            status=step_status,
            input_summary=input_summary,
            output_summary=output_summary,
            error_message=error_message,
            duration_ms=duration_ms,
            started_at=now,
            finished_at=now if finished else None,
        )
        for idx, w in enumerate(self.workflow_executions):
            if w.id == workflow_execution_id:
                self.workflow_executions[idx] = w.model_copy(update={"steps": [*w.steps, st]})
                break
        return st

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
        ap = ApprovalRequestResponse(
            id=str(uuid4()),
            workflow_execution_id=workflow_execution_id,
            request_type=request_type,
            entity_type=entity_type,
            entity_id=entity_id,
            title=title,
            description=description,
            requested_by=requested_by,
            assigned_role=assigned_role,
            target_user_id=target_user_id,
            status=ApprovalStatus.PENDING,
            metadata=metadata or {},
            created_at=datetime.now(timezone.utc),
        )
        self.approval_requests.insert(0, ap)
        return ap

    def list_approval_requests(
        self,
        assigned_role: str | None = None,
        target_user_id: str | None = None,
        limit: int = 60,
        access_token: str | None = None,
    ) -> list[ApprovalRequestResponse]:
        rows = self.approval_requests
        if assigned_role:
            rows = [a for a in rows if a.assigned_role == assigned_role]
        if target_user_id:
            rows = [a for a in rows if a.target_user_id == target_user_id]
        return rows[:limit]

    def get_approval_request_by_id(
        self, approval_id: str, access_token: str | None = None
    ) -> ApprovalRequestResponse | None:
        return next((a for a in self.approval_requests if a.id == approval_id), None)

    def decide_approval_request(
        self,
        approval_id: str,
        decision: ApprovalStatus,
        decided_by: str,
        note: str | None = None,
        access_token: str | None = None,
    ) -> ApprovalRequestResponse | None:
        for idx, a in enumerate(self.approval_requests):
            if a.id == approval_id:
                updated = a.model_copy(
                    update={
                        "status": decision,
                        "decision_note": note,
                        "decided_by": decided_by,
                        "decided_at": datetime.now(timezone.utc),
                    }
                )
                self.approval_requests[idx] = updated
                return updated
        return None


class FakeTokenVerifier:
    """Maps static test tokens to verified user identities."""

    TOKEN_MAP = {
        "token-resident-1": (RESIDENT_1_ID, "resident1@nestly.local", None, None, True),
        "token-resident-2": (RESIDENT_2_ID, "resident2@nestly.local", None, None, True),
        "token-admin": (ADMIN_ID, "admin@nestly.local", None, None, True),
        "token-security": (SECURITY_ID, "security@nestly.local", None, None, True),
        "token-technician": (TECHNICIAN_ID, "tech1@nestly.local", None, None, True),
        "token-google-new": (
            "99999999-9999-4999-8999-999999999999",
            "new.google.user@gmail.com",
            "Riya Sharma",
            "https://lh3.googleusercontent.com/a/example-avatar",
            True,
        ),
        "token-google-linked-admin": (
            ADMIN_ID,
            "admin@nestly.local",
            "Priya Google",
            "https://lh3.googleusercontent.com/a/admin-avatar",
            True,
        ),
        "token-staff-invited-unverified": (
            "77777777-7777-4777-8777-777777777771",
            "alex.guard@nestly.local",
            "Alex Guard",
            None,
            False,
        ),
        "token-staff-invited-verified": (
            "77777777-7777-4777-8777-777777777771",
            "alex.guard@nestly.local",
            "Alex Guard",
            None,
            True,
        ),
        "token-maint-invited-verified": (
            "77777777-7777-4777-8777-777777777772",
            "sam.fix@nestly.local",
            "Sam Fix",
            None,
            True,
        ),
    }

    def verify(self, token: str, settings: Settings) -> AuthenticatedIdentity:
        if token not in self.TOKEN_MAP:
            raise ApiError(
                status_code=401,
                detail="Invalid or expired authentication token.",
                error_code="INVALID_TOKEN",
            )
        user_id, email, display_name, avatar_url, email_verified = self.TOKEN_MAP[token]
        return AuthenticatedIdentity(
            user_id=user_id,
            email=email,
            access_token=token,
            display_name=display_name,
            avatar_url=avatar_url,
            email_verified=email_verified,
        )


@pytest.fixture
def test_repo() -> InMemoryTestRepository:
    """Populate a clean multi-role community dataset for each test."""
    now = datetime.now(timezone.utc)
    apt_a101 = ApartmentSummary(
        id=APT_A101,
        block="A",
        unit_number="101",
        floor_number=1,
        status="occupied",
        relationship="owner",
    )
    apt_a103 = ApartmentSummary(
        id=APT_A103,
        block="A",
        unit_number="103",
        floor_number=1,
        status="vacant",
        relationship="owner",
    )
    apt_b201 = ApartmentSummary(
        id=APT_B201,
        block="B",
        unit_number="201",
        floor_number=2,
        status="occupied",
        relationship="tenant",
    )

    return InMemoryTestRepository(
        apartments={APT_A101: apt_a101, APT_A103: apt_a103, APT_B201: apt_b201},
        profiles={
            RESIDENT_1_ID: CurrentUserResponse(
                id=RESIDENT_1_ID,
                email="resident1@nestly.local",
                role=UserRole.RESIDENT,
                display_name="Aarav Mehta",
                created_at=now,
                apartments=[apt_a101],
            ),
            RESIDENT_2_ID: CurrentUserResponse(
                id=RESIDENT_2_ID,
                email="resident2@nestly.local",
                role=UserRole.RESIDENT,
                display_name="Maya Lin",
                created_at=now,
                apartments=[apt_b201],
            ),
            ADMIN_ID: CurrentUserResponse(
                id=ADMIN_ID,
                email="admin@nestly.local",
                role=UserRole.ADMIN,
                display_name="Priya Nair",
                created_at=now,
                apartments=[],
            ),
            SECURITY_ID: CurrentUserResponse(
                id=SECURITY_ID,
                email="security@nestly.local",
                role=UserRole.SECURITY,
                display_name="Gate Desk Alpha",
                created_at=now,
                apartments=[],
            ),
            TECHNICIAN_ID: CurrentUserResponse(
                id=TECHNICIAN_ID,
                email="tech1@nestly.local",
                role=UserRole.MAINTENANCE,
                display_name="Carlos Rivera",
                skills=["plumbing", "hvac"],
                created_at=now,
                apartments=[],
            ),
        },
        technicians=[
            TechnicianResponse(
                id=TECH_RECORD_ID,
                profile_id=TECHNICIAN_ID,
                display_name="Carlos Rivera",
                skills=["plumbing", "hvac"],
                availability_status="available",
                active=True,
            )
        ],
        vendors=[
            VendorResponse(
                id=VENDOR_1_ID,
                name="GreenBasket Wholesale (Demo)",
                location_area="Sector 4",
                contact="demo@example.com",
                source="curated_demo",
                active=True,
            ),
            VendorResponse(
                id=VENDOR_2_ID,
                name="FarmDirect Co-op (Demo)",
                location_area="Market Yard",
                contact="coop-demo@example.com",
                source="curated_demo",
                active=True,
            ),
        ],
        vendor_quotes=[
            VendorQuoteResponse(
                id="33333333-3333-4333-8333-333333333901",
                vendor_id=VENDOR_1_ID,
                product="Organic Tomatoes",
                unit="kg",
                price=2.40,
                availability=True,
                quote_time=now,
                source_type="demo",
            ),
            VendorQuoteResponse(
                id="33333333-3333-4333-8333-333333333902",
                vendor_id=VENDOR_2_ID,
                product="Organic Tomatoes",
                unit="kg",
                price=2.15,
                availability=True,
                quote_time=now,
                source_type="demo",
            ),
        ],
        group_orders=[
            GroupOrderResponse(
                id=GROUP_ORDER_1_ID,
                proposal_status="open_for_approval",
                vendor_id=VENDOR_1_ID,
                vendor_name="GreenBasket Wholesale (Demo)",
                total_estimate=12.00,
                approval_status="pending",
                order_status="pending",
                source_type="demo",
                expires_at=now + timedelta(days=2),
                created_at=now,
                items=[
                    GroupOrderItemResponse(
                        id="44444444-4444-4444-8444-444444444901",
                        product="Organic Tomatoes",
                        quantity=5,
                        unit="kg",
                        unit_price=2.40,
                        line_total=12.00,
                    )
                ],
                participants=[
                    OrderParticipantResponse(
                        id="44444444-4444-4444-8444-444444444902",
                        resident_id=RESIDENT_1_ID,
                        quantity_share="5 kg Tomatoes",
                        amount_share=12.00,
                        approval_status="pending",
                    )
                ],
            )
        ],
        facilities=[
            FacilityResponse(
                id=FACILITY_TENNIS_ID,
                name="Rooftop Tennis Court",
                description="Synthetic court",
                capacity=4,
                opening_hours={"open": "06:00", "close": "21:00"},
                booking_duration_minutes=60,
                active=True,
            )
        ],
        grocery_categories=[
            GroceryCategoryResponse(
                id=CAT_PRODUCE_ID,
                slug="fruits-vegetables",
                name="Fruits and vegetables",
                description="Fresh farm produce",
                sort_order=1,
            ),
            GroceryCategoryResponse(
                id=CAT_BAKERY_ID,
                slug="bakery",
                name="Bakery",
                description="Artisan breads and loaves",
                sort_order=3,
            ),
        ],
        grocery_products=[
            GroceryProductResponse(
                id=PROD_TOMATOES_ID,
                category_id=CAT_PRODUCE_ID,
                category_slug="fruits-vegetables",
                category_name="Fruits and vegetables",
                name="Organic Tomatoes",
                description="Vine-ripened farm tomatoes.",
                unit="kg",
                price=3.20,
                bulk_price=2.15,
                min_bulk_quantity=10.0,
                stock_quantity=25.0,
                reserved_quantity=0.0,
                active=True,
            ),
            GroceryProductResponse(
                id=PROD_BREAD_ID,
                category_id=CAT_BAKERY_ID,
                category_slug="bakery",
                category_name="Bakery",
                name="Artisan Sourdough Bread",
                description="Fresh crusty sourdough loaf.",
                unit="loaf",
                price=4.20,
                bulk_price=2.90,
                min_bulk_quantity=8.0,
                stock_quantity=15.0,
                reserved_quantity=0.0,
                active=True,
            ),
        ],
        ai_agents=[
            AIAgentResponse(id=str(uuid4()), agent_key="resident_agent", display_name="Resident Agent", domain="resident", enabled=True, responsibilities=["Resident profile, bookings & orders"]),
            AIAgentResponse(id=str(uuid4()), agent_key="security_agent", display_name="Security Agent", domain="visitor", enabled=True, responsibilities=["Visitor registration, anomalies & incidents"]),
            AIAgentResponse(id=str(uuid4()), agent_key="booking_agent", display_name="Booking Agent", domain="facility", enabled=True, responsibilities=["Facility discovery, availability & reservations"]),
            AIAgentResponse(id=str(uuid4()), agent_key="grocery_agent", display_name="Grocery Agent", domain="procurement", enabled=True, responsibilities=["Demand analysis & bulk group purchasing"]),
            AIAgentResponse(id=str(uuid4()), agent_key="maintenance_agent", display_name="Maintenance Agent", domain="maintenance", enabled=True, responsibilities=["Triage complaints & assign technicians"]),
            AIAgentResponse(id=str(uuid4()), agent_key="notification_agent", display_name="Notification Agent", domain="notification", enabled=True, responsibilities=["Multi-channel alerts & deduplication"]),
        ],
        workflow_definitions=[
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="visitor_registered_wf", name="Visitor Registration & Host Approval", trigger_event="visitor_registered", agent_key="security_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="visitor_approved_wf", name="Visitor Approval Gate Notification", trigger_event="visitor_approved", agent_key="security_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="booking_created_wf", name="Booking Confirmation & Reminder", trigger_event="booking_created", agent_key="booking_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="booking_cancelled_wf", name="Booking Cancellation Cleanup", trigger_event="booking_cancelled", agent_key="booking_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="grocery_order_placed_wf", name="Grocery Order Fulfillment", trigger_event="grocery_order_placed", agent_key="grocery_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="group_purchase_target_reached_wf", name="Group Buy Bulk Approval Checkpoint", trigger_event="group_purchase_target_reached", agent_key="grocery_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="complaint_submitted_wf", name="Complaint Triage & Technician Suggestion", trigger_event="complaint_submitted", agent_key="maintenance_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="ticket_assigned_wf", name="Technician Dispatch Notification", trigger_event="ticket_assigned", agent_key="maintenance_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="ticket_completed_wf", name="Maintenance Completion Confirmation", trigger_event="ticket_completed", agent_key="maintenance_agent", enabled=True, max_retries=2),
            WorkflowDefinitionResponse(id=str(uuid4()), workflow_key="emergency_incident_reported_wf", name="Emergency Incident Escalation", trigger_event="emergency_incident_reported", agent_key="security_agent", enabled=True, max_retries=2),
        ],
    )


@pytest.fixture
def client(test_repo: InMemoryTestRepository) -> TestClient:
    """Create FastAPI TestClient wired to fake verifier, test repo, and offline settings."""
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: test_repo
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="",
        supabase_anon_key="",
        supabase_service_role_key="",
        gemini_api_key="",
    )
    return TestClient(app)
