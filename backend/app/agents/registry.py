"""Allowlisted typed tool registry wrapping FastAPI domain services."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable
from uuid import UUID

from app.agents.state import ToolResult
from app.core.config import Settings
from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintCreate,
    ComplaintPriority,
    ConfirmResolutionRequest,
    WorkOrderCreate,
    WorkOrderStatus,
    WorkOrderStatusUpdate,
)
from app.schemas.facility import BookingCreate, BookingStatus
from app.schemas.grocery import GroceryRequestCreate, GroupOrderProposeRequest
from app.schemas.grocery_marketplace import GroupCampaignCreate, GroupCampaignJoinRequest
from app.schemas.security_ops import (
    AlertSeverity,
    AlertType,
    DeliveryStatus,
    SecurityAlertCreate,
)
from app.schemas.visitor import VisitorCategory, VisitorCreate
from app.services import (
    complaint_service,
    facility_service,
    grocery_marketplace_service,
    grocery_service,
    maintenance_service,
    notification_service,
    resident_service,
    security_service,
    visitor_service,
)

SENSITIVE_KEYS = {"password", "token", "secret", "key", "authorization", "service_role"}


def scrub_sensitive(data: dict[str, Any]) -> dict[str, Any]:
    """Redact sensitive keys before writing tool inputs to agent_execution_logs."""
    cleaned: dict[str, Any] = {}
    for k, v in data.items():
        if any(s in k.lower() for s in SENSITIVE_KEYS):
            cleaned[k] = "[REDACTED]"
        elif isinstance(v, dict):
            cleaned[k] = scrub_sensitive(v)
        else:
            cleaned[k] = v
    return cleaned


@dataclass(frozen=True)
class ToolDefinition:
    """Metadata and handler for a single allowlisted agent tool."""

    name: str
    domain: str
    is_write: bool
    description: str
    handler: Callable[..., ToolResult]


class ToolRegistry:
    """Allowlisted registry executing domain services with actor authorization & idempotency."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self._register_defaults()

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def list_names(self) -> list[str]:
        return sorted(self._tools.keys())

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def execute(
        self,
        tool_name: str,
        args: dict[str, Any],
        actor: CurrentUserResponse,
        settings: Settings,
        repo: DataRepository,
        access_token: str | None = None,
        idempotency_key: str | None = None,
    ) -> ToolResult:
        tool = self._tools.get(tool_name)
        if tool is None:
            return ToolResult(
                success=False,
                error_code="TOOL_NOT_ALLOWLISTED",
                message=f"Tool '{tool_name}' is not in the allowlisted tool registry.",
                retryable=False,
            )

        if tool.is_write and idempotency_key:
            scoped_key = f"{actor.id}:{tool_name}:{idempotency_key}"
            cached = repo.get_idempotency_record(scoped_key, actor.id, access_token)
            if cached is not None:
                return ToolResult(**cached)

        try:
            result = tool.handler(
                args=args,
                actor=actor,
                settings=settings,
                repo=repo,
                access_token=access_token,
            )
        except ApiError as exc:
            result = ToolResult(
                success=False,
                error_code=exc.error_code,
                message=str(exc.detail),
                retryable=exc.status_code >= 500,
            )
        except ValueError as exc:
            result = ToolResult(
                success=False,
                error_code="INVALID_TOOL_ARGS",
                message=str(exc),
                retryable=False,
            )
        except Exception as exc:
            result = ToolResult(
                success=False,
                error_code="TOOL_EXECUTION_ERROR",
                message=f"Unexpected error executing {tool_name}: {type(exc).__name__}",
                retryable=True,
            )

        if tool.is_write and idempotency_key and result.success:
            scoped_key = f"{actor.id}:{tool_name}:{idempotency_key}"
            repo.save_idempotency_record(
                scoped_key, actor.id, tool_name, result.model_dump(mode="json"), access_token
            )
        return result

    def _register_defaults(self) -> None:
        # --- Resident & Notification tools ---
        self.register(
            ToolDefinition(
                name="get_resident_profile",
                domain="resident",
                is_write=False,
                description="Retrieve authorized resident profile, apartments, family count, and dashboard summary.",
                handler=self._get_resident_profile,
            )
        )
        self.register(
            ToolDefinition(
                name="get_community_overview",
                domain="resident",
                is_write=False,
                description="Retrieve active community notices, upcoming events, and emergency contacts.",
                handler=self._get_community_overview,
            )
        )
        self.register(
            ToolDefinition(
                name="get_resident_bookings",
                domain="resident",
                is_write=False,
                description="Retrieve permitted facility bookings for the signed-in resident or admin.",
                handler=self._get_resident_bookings,
            )
        )
        self.register(
            ToolDefinition(
                name="get_resident_deliveries",
                domain="resident",
                is_write=False,
                description="Retrieve apartment deliveries logged at the security gate.",
                handler=self._get_resident_deliveries,
            )
        )
        self.register(
            ToolDefinition(
                name="get_notifications",
                domain="notification",
                is_write=False,
                description="Retrieve unread count and recent notifications for the signed-in user.",
                handler=self._get_notifications,
            )
        )
        self.register(
            ToolDefinition(
                name="mark_notifications_read",
                domain="notification",
                is_write=True,
                description="Mark one or all unread notifications as read for the signed-in user.",
                handler=self._mark_notifications_read,
            )
        )
        self.register(
            ToolDefinition(
                name="notify_resident",
                domain="notification",
                is_write=True,
                description="Send a deduplicated notification to an authorized recipient (staff or self).",
                handler=self._notify_resident,
            )
        )

        # --- Maintenance tools ---
        self.register(
            ToolDefinition(
                name="get_complaint",
                domain="maintenance",
                is_write=False,
                description="Fetch permitted complaints or a specific complaint by ID.",
                handler=self._get_complaint,
            )
        )
        self.register(
            ToolDefinition(
                name="get_work_orders",
                domain="maintenance",
                is_write=False,
                description="Fetch maintenance work orders assigned to the technician or all work orders for admin.",
                handler=self._get_work_orders,
            )
        )
        self.register(
            ToolDefinition(
                name="create_complaint",
                domain="maintenance",
                is_write=True,
                description="Submit a new resident complaint via backend validation.",
                handler=self._create_complaint,
            )
        )
        self.register(
            ToolDefinition(
                name="classify_complaint",
                domain="maintenance",
                is_write=False,
                description="Suggest complaint category and urgency (advisory only).",
                handler=self._classify_complaint,
            )
        )
        self.register(
            ToolDefinition(
                name="get_available_technicians",
                domain="maintenance",
                is_write=False,
                description="Retrieve eligible available technicians ranked by skill and workload.",
                handler=self._get_available_technicians,
            )
        )
        self.register(
            ToolDefinition(
                name="assign_technician",
                domain="maintenance",
                is_write=True,
                description="Assign an active technician to a complaint (admin only).",
                handler=self._assign_technician,
            )
        )
        self.register(
            ToolDefinition(
                name="verify_resolution",
                domain="maintenance",
                is_write=True,
                description="Confirm resolution and close a resolved complaint.",
                handler=self._verify_resolution,
            )
        )
        self.register(
            ToolDefinition(
                name="create_maintenance_ticket",
                domain="maintenance",
                is_write=True,
                description="Create a validated maintenance complaint ticket with rule-based priority.",
                handler=self._create_complaint,
            )
        )
        self.register(
            ToolDefinition(
                name="update_ticket_status",
                domain="maintenance",
                is_write=True,
                description="Update work order ticket progress (assigned technician or admin).",
                handler=self._update_ticket_status,
            )
        )

        # --- Visitor tools (NO AI approval tool allowed!) ---
        self.register(
            ToolDefinition(
                name="get_host_resident",
                domain="visitor",
                is_write=False,
                description="Verify host apartment and resident records.",
                handler=self._get_host_resident,
            )
        )
        self.register(
            ToolDefinition(
                name="get_visitor_status",
                domain="visitor",
                is_write=False,
                description="List permitted visitor requests and current approval states.",
                handler=self._get_visitor_status,
            )
        )
        self.register(
            ToolDefinition(
                name="register_visitor",
                domain="visitor",
                is_write=True,
                description="Register a pending visitor and notify host resident for approval.",
                handler=self._register_visitor,
            )
        )
        self.register(
            ToolDefinition(
                name="create_visitor_request",
                domain="visitor",
                is_write=True,
                description="Create a visitor entry approval request for the host apartment.",
                handler=self._register_visitor,
            )
        )
        self.register(
            ToolDefinition(
                name="check_visitor_anomalies",
                domain="visitor",
                is_write=False,
                description="Analyze visitor records with deterministic rules to flag expired checked-in or repeated rejected passes.",
                handler=self._check_visitor_anomalies,
            )
        )
        self.register(
            ToolDefinition(
                name="report_security_incident",
                domain="visitor",
                is_write=True,
                description="Create a security incident alert and notify administrators (security/admin only).",
                handler=self._report_security_incident,
            )
        )

        # --- Procurement tools (NO AI approval commit tool allowed!) ---
        self.register(
            ToolDefinition(
                name="get_resident_orders",
                domain="procurement",
                is_write=False,
                description="Retrieve resident grocery requests and group orders.",
                handler=self._get_resident_orders,
            )
        )
        self.register(
            ToolDefinition(
                name="submit_grocery_request",
                domain="procurement",
                is_write=True,
                description="Submit a resident grocery request.",
                handler=self._submit_grocery_request,
            )
        )
        self.register(
            ToolDefinition(
                name="calculate_group_quantity",
                domain="procurement",
                is_write=False,
                description="Normalize units and aggregate open grocery demand.",
                handler=self._calculate_group_quantity,
            )
        )
        self.register(
            ToolDefinition(
                name="compare_vendor_prices",
                domain="procurement",
                is_write=False,
                description="Compare vendor quotes (labeled demo or real).",
                handler=self._compare_vendor_prices,
            )
        )
        self.register(
            ToolDefinition(
                name="generate_order_summary",
                domain="procurement",
                is_write=True,
                description="Create a group order proposal requiring resident approvals (admin only).",
                handler=self._generate_order_summary,
            )
        )
        self.register(
            ToolDefinition(
                name="analyze_grocery_demand",
                domain="procurement",
                is_write=False,
                description="Analyze live community grocery demand & order history for bulk purchase savings.",
                handler=self._analyze_grocery_demand,
            )
        )
        self.register(
            ToolDefinition(
                name="recommend_group_purchases",
                domain="procurement",
                is_write=True,
                description="Create AI-recommended open group purchase campaigns from verified demand (admin only; never places supplier orders).",
                handler=self._recommend_group_purchases,
            )
        )
        self.register(
            ToolDefinition(
                name="join_group_purchase",
                domain="procurement",
                is_write=True,
                description="Join an open community group purchase campaign at deterministic bulk pricing.",
                handler=self._join_group_purchase,
            )
        )
        self.register(
            ToolDefinition(
                name="create_group_campaign",
                domain="procurement",
                is_write=True,
                description="Launch a community bulk purchase campaign (admin only).",
                handler=self._create_group_campaign,
            )
        )
        self.register(
            ToolDefinition(
                name="calculate_bulk_quantity",
                domain="procurement",
                is_write=False,
                description="Compute combined bulk grocery quantities across residents deterministically.",
                handler=self._calculate_group_quantity,
            )
        )

        # --- Facility tools ---
        self.register(
            ToolDefinition(
                name="list_facilities",
                domain="facility",
                is_write=False,
                description="List active community facilities and rules.",
                handler=self._list_facilities,
            )
        )
        self.register(
            ToolDefinition(
                name="check_facility_availability",
                domain="facility",
                is_write=False,
                description="Check confirmed bookings and free windows for a facility and date.",
                handler=self._check_facility_availability,
            )
        )
        self.register(
            ToolDefinition(
                name="recommend_facility_slots",
                domain="facility",
                is_write=False,
                description="Recommend open time slots for a facility and date based on live bookings.",
                handler=self._recommend_facility_slots,
            )
        )
        self.register(
            ToolDefinition(
                name="create_booking",
                domain="facility",
                is_write=True,
                description="Reserve a facility slot with backend conflict prevention.",
                handler=self._create_booking,
            )
        )
        self.register(
            ToolDefinition(
                name="cancel_booking",
                domain="facility",
                is_write=True,
                description="Cancel a permitted facility booking.",
                handler=self._cancel_booking,
            )
        )

    # --- Handler implementations calling domain services ---
    def _get_complaint(self, args, actor, settings, repo, access_token) -> ToolResult:
        cid = args.get("complaint_id")
        if cid:
            comp = complaint_service.get_permitted_complaint(actor, str(cid), repo, access_token)
            return ToolResult(success=True, data=comp.model_dump(mode="json"), message="Complaint retrieved.")
        res = complaint_service.list_permitted_complaints(actor, repo, limit=10, offset=0, access_token=access_token)
        return ToolResult(
            success=True,
            data={"total": res.total, "items": [c.model_dump(mode="json") for c in res.items]},
            message=f"Retrieved {res.total} complaint(s).",
        )

    def _get_work_orders(self, args, actor, settings, repo, access_token) -> ToolResult:
        res = maintenance_service.list_work_orders(actor, repo, limit=15, offset=0, access_token=access_token)
        active_count = sum(1 for wo in res.items if wo.status.value in {"assigned", "in_progress"})
        return ToolResult(
            success=True,
            data={
                "total": res.total,
                "active_count": active_count,
                "items": [wo.model_dump(mode="json") for wo in res.items],
            },
            message=f"Retrieved {res.total} work order(s) ({active_count} active).",
        )

    def _create_complaint(self, args, actor, settings, repo, access_token) -> ToolResult:
        payload = ComplaintCreate(
            category=ComplaintCategory(args.get("category", "other")),
            description=str(args.get("description", "")),
            priority=ComplaintPriority(args.get("priority", "medium")),
            apartment_id=UUID(args["apartment_id"]) if args.get("apartment_id") else None,
        )
        created = complaint_service.submit_complaint(actor, payload, repo, access_token)
        return ToolResult(
            success=True,
            data=created.model_dump(mode="json"),
            message=f"Complaint {created.id[:8]} created with status '{created.status.value}'.",
        )

    def _classify_complaint(self, args, actor, settings, repo, access_token) -> ToolResult:
        cid = str(args["complaint_id"])
        res = complaint_service.classify_complaint_advisory(actor, cid, settings, repo, access_token)
        return ToolResult(
            success=True,
            data=res.model_dump(mode="json"),
            message=(
                f"Suggested category={res.suggested_category.value}, "
                f"urgency={res.suggested_priority.value} ({res.source})."
            ),
        )

    def _get_available_technicians(self, args, actor, settings, repo, access_token) -> ToolResult:
        cat_raw = args.get("category")
        cat = ComplaintCategory(cat_raw) if cat_raw else None
        techs = maintenance_service.get_eligible_technicians(actor, cat, repo, access_token)
        if not techs:
            return ToolResult(
                success=False,
                error_code="NO_AVAILABLE_TECHNICIAN",
                message="No available technicians found; escalation required.",
                retryable=False,
            )
        return ToolResult(
            success=True,
            data=[t.model_dump(mode="json") for t in techs],
            message=f"Found {len(techs)} eligible technician(s).",
        )

    def _assign_technician(self, args, actor, settings, repo, access_token) -> ToolResult:
        raw_cid = args.get("complaint_id")
        if not raw_cid:
            listed = complaint_service.list_permitted_complaints(
                actor, repo, limit=25, offset=0, access_token=access_token
            )
            open_comp = next(
                (
                    c
                    for c in listed.items
                    if c.status.value in {"submitted", "triaged"}
                ),
                None,
            )
            if open_comp is None:
                return ToolResult(
                    success=False,
                    error_code="NO_OPEN_COMPLAINT",
                    message="No unassigned open complaints found to dispatch.",
                )
            raw_cid = open_comp.id

        comp = complaint_service.get_permitted_complaint(actor, str(raw_cid), repo, access_token)
        raw_tid = args.get("technician_id")
        if not raw_tid:
            eligible = maintenance_service.get_eligible_technicians(
                actor, comp.category, repo, access_token
            )
            if not eligible:
                return ToolResult(
                    success=False,
                    error_code="NO_AVAILABLE_TECHNICIAN",
                    message="No available technicians found; escalation required.",
                    retryable=False,
                )
            raw_tid = eligible[0].technician.id

        payload = WorkOrderCreate(
            complaint_id=UUID(str(raw_cid)),
            technician_id=UUID(str(raw_tid)),
        )
        wo = maintenance_service.assign_work_order(actor, payload, repo, access_token)
        return ToolResult(
            success=True,
            data=wo.model_dump(mode="json"),
            message=f"Assigned technician '{wo.technician_name or wo.technician_id}' (work order {wo.id[:8]}).",
        )

    def _verify_resolution(self, args, actor, settings, repo, access_token) -> ToolResult:
        req = ConfirmResolutionRequest(note=args.get("note"))
        comp = complaint_service.confirm_complaint_resolution(
            actor, str(args["complaint_id"]), req.note, repo, access_token
        )
        return ToolResult(
            success=True,
            data=comp.model_dump(mode="json"),
            message=f"Complaint {comp.id[:8]} confirmed and closed.",
        )

    def _get_host_resident(self, args, actor, settings, repo, access_token) -> ToolResult:
        apt_id = str(args.get("apartment_id") or (actor.apartments[0].id if actor.apartments else ""))
        if not apt_id:
            return ToolResult(
                success=False,
                error_code="APARTMENT_NOT_FOUND",
                message="No host apartment specified or linked.",
            )
        residents = repo.list_resident_ids_for_apartment(apt_id, access_token)
        if not residents:
            return ToolResult(
                success=False,
                error_code="HOST_RESIDENT_NOT_FOUND",
                message="No active resident found for that apartment.",
            )
        return ToolResult(
            success=True,
            data={"apartment_id": apt_id, "resident_count": len(residents)},
            message=f"Verified {len(residents)} active host resident(s) for apartment.",
        )

    def _get_visitor_status(self, args, actor, settings, repo, access_token) -> ToolResult:
        res = visitor_service.list_visitors(actor, repo, limit=10, offset=0, access_token=access_token)
        return ToolResult(
            success=True,
            data={"total": res.total, "items": [v.model_dump(mode="json") for v in res.items]},
            message=f"Retrieved {res.total} visitor record(s).",
        )

    def _register_visitor(self, args, actor, settings, repo, access_token) -> ToolResult:
        apt_id = str(args.get("host_apartment_id") or (actor.apartments[0].id if actor.apartments else ""))
        if not apt_id:
            apts = repo.list_apartments(None, access_token)
            if not apts:
                return ToolResult(
                    success=False,
                    error_code="APARTMENT_NOT_FOUND",
                    message="No apartment available to register visitor.",
                )
            apt_id = apts[0].id

        now = datetime.now(timezone.utc)
        expected_at = (
            datetime.fromisoformat(args["expected_at"])
            if args.get("expected_at")
            else now + timedelta(minutes=30)
        )
        expiry_at = (
            datetime.fromisoformat(args["expiry_at"])
            if args.get("expiry_at")
            else expected_at + timedelta(hours=4)
        )
        raw_cat = str(args.get("visitor_category") or "").lower()
        purpose_lower = str(args.get("purpose") or "").lower()
        if raw_cat in {c.value for c in VisitorCategory}:
            cat = VisitorCategory(raw_cat)
        elif any(w in purpose_lower for w in ("deliver", "package", "parcel", "courier", "food")):
            cat = VisitorCategory.DELIVERY
        elif any(w in purpose_lower for w in ("cab", "taxi", "uber", "ola", "ride")):
            cat = VisitorCategory.CAB
        elif any(w in purpose_lower for w in ("plumb", "electric", "repair", "technician", "service", "clean")):
            cat = VisitorCategory.SERVICE_PROVIDER
        else:
            cat = VisitorCategory.GUEST

        payload = VisitorCreate(
            host_apartment_id=UUID(apt_id),
            visitor_name=str(args.get("visitor_name", "Guest")),
            visitor_category=cat,
            purpose=str(args.get("purpose", "Resident visit")),
            expected_at=expected_at,
            expiry_at=expiry_at,
        )
        visitor = visitor_service.register_visitor(actor, payload, repo, access_token)
        return ToolResult(
            success=True,
            data=visitor.model_dump(mode="json"),
            requires_human_approval=True,
            message=(
                f"Visitor '{visitor.visitor_name}' registered as pending; "
                "authenticated host resident approval is required before entry."
            ),
        )

    def _get_resident_orders(self, args, actor, settings, repo, access_token) -> ToolResult:
        reqs = grocery_service.list_grocery_requests(actor, repo, limit=20, offset=0, access_token=access_token)
        orders = grocery_service.list_group_orders(actor, repo, access_token)
        return ToolResult(
            success=True,
            data={
                "grocery_requests": [r.model_dump(mode="json") for r in reqs.items],
                "group_orders": [o.model_dump(mode="json") for o in orders],
            },
            message=f"Found {reqs.total} grocery request(s) and {len(orders)} group order(s).",
        )

    def _submit_grocery_request(self, args, actor, settings, repo, access_token) -> ToolResult:
        payload = GroceryRequestCreate(
            product=str(args.get("product", "")),
            quantity=float(args.get("quantity", 1)),
            unit=str(args.get("unit", "kg")),
            requested_for=(
                date.fromisoformat(args["requested_for"])
                if args.get("requested_for")
                else date.today() + timedelta(days=2)
            ),
            apartment_id=UUID(args["apartment_id"]) if args.get("apartment_id") else None,
        )
        req = grocery_service.submit_grocery_request(actor, payload, repo, access_token)
        return ToolResult(
            success=True,
            data=req.model_dump(mode="json"),
            message=f"Recorded grocery request for {req.quantity} {req.unit} {req.product}.",
        )

    def _calculate_group_quantity(self, args, actor, settings, repo, access_token) -> ToolResult:
        agg = grocery_service.aggregate_grocery_demand(actor, repo, access_token)
        return ToolResult(
            success=True,
            data=agg.model_dump(mode="json"),
            message=f"Aggregated {len(agg.items)} demand bucket(s) ({len(agg.unit_mismatches)} mismatch warnings).",
        )

    def _compare_vendor_prices(self, args, actor, settings, repo, access_token) -> ToolResult:
        options = grocery_service.compare_vendors_for_product(
            actor, args.get("product"), repo, access_token
        )
        if not options:
            return ToolResult(
                success=False,
                error_code="NO_VENDOR_QUOTES",
                message="No vendor quotes available for the requested item.",
            )
        return ToolResult(
            success=True,
            data=[o.model_dump(mode="json") for o in options],
            message=f"Compared {len(options)} vendor quote(s) (source_type={options[0].source_type}).",
        )

    def _generate_order_summary(self, args, actor, settings, repo, access_token) -> ToolResult:
        payload = GroupOrderProposeRequest(
            vendor_id=UUID(str(args["vendor_id"])),
            product=str(args["product"]),
            requested_for=(
                date.fromisoformat(args["requested_for"]) if args.get("requested_for") else None
            ),
        )
        order = grocery_service.propose_group_order(actor, payload, repo, access_token)
        return ToolResult(
            success=True,
            data=order.model_dump(mode="json"),
            requires_human_approval=True,
            message=(
                f"Created {order.source_type.upper()} group order proposal ({order.id[:8]}) "
                "pending explicit resident approvals."
            ),
        )

    def _analyze_grocery_demand(self, args, actor, settings, repo, access_token) -> ToolResult:
        analysis = grocery_marketplace_service.analyze_demand_and_recommend(
            actor=actor,
            create_recommendations=False,
            settings=settings,
            repo=repo,
            access_token=access_token,
        )
        return ToolResult(
            success=True,
            data=analysis.model_dump(mode="json"),
            message=analysis.summary,
        )

    def _recommend_group_purchases(self, args, actor, settings, repo, access_token) -> ToolResult:
        analysis = grocery_marketplace_service.analyze_demand_and_recommend(
            actor=actor,
            create_recommendations=True,
            settings=settings,
            repo=repo,
            access_token=access_token,
        )
        return ToolResult(
            success=True,
            data=analysis.model_dump(mode="json"),
            requires_human_approval=bool(analysis.created_campaign_ids),
            message=analysis.summary,
        )

    def _join_group_purchase(self, args, actor, settings, repo, access_token) -> ToolResult:
        campaigns = grocery_marketplace_service.list_campaigns(repo, access_token)
        raw_cid = str(args.get("campaign_id") or "")
        if not raw_cid and campaigns:
            needle = str(args.get("product") or "").lower()
            matched = next(
                (
                    c
                    for c in campaigns
                    if c.status.value in {"open", "target_reached"}
                    and (not needle or needle in (c.product_name or c.title).lower())
                ),
                None,
            )
            raw_cid = matched.id if matched else ""
        if not raw_cid:
            return ToolResult(
                success=False,
                error_code="CAMPAIGN_NOT_FOUND",
                message="No open group purchase campaign matched.",
            )
        qty = float(args.get("quantity", 1.0))
        updated = grocery_marketplace_service.join_campaign(
            actor=actor,
            campaign_id=raw_cid,
            payload=GroupCampaignJoinRequest(quantity=qty),
            repo=repo,
            access_token=access_token,
        )
        return ToolResult(
            success=True,
            data=updated.model_dump(mode="json"),
            message=(
                f"Joined {updated.campaign_reference} ({updated.current_quantity}/{updated.target_quantity} "
                f"{updated.unit}, status={updated.status.value})."
            ),
        )

    def _list_facilities(self, args, actor, settings, repo, access_token) -> ToolResult:
        facs = facility_service.list_facilities(
            repo, include_inactive=False, access_token=access_token
        )
        return ToolResult(
            success=True,
            data=[f.model_dump(mode="json") for f in facs],
            message=f"Found {len(facs)} active community facility(ies).",
        )

    def _check_facility_availability(self, args, actor, settings, repo, access_token) -> ToolResult:
        facs = facility_service.list_facilities(
            repo, include_inactive=False, access_token=access_token
        )
        fid = args.get("facility_id") or (facs[0].id if facs else None)
        if not fid:
            return ToolResult(
                success=False,
                error_code="FACILITY_NOT_FOUND",
                message="No active facilities found.",
            )
        target_d = (
            date.fromisoformat(args["date"])
            if args.get("date")
            else date.today() + timedelta(days=1)
        )
        avail = facility_service.get_facility_availability(str(fid), target_d, repo, access_token)
        open_count = sum(1 for s in avail.time_slots if s.available)
        return ToolResult(
            success=True,
            data=avail.model_dump(mode="json"),
            message=(
                f"{avail.facility.name} on {avail.date}: "
                f"{len(avail.confirmed_bookings)} confirmed booking(s), {open_count} open slot(s)."
            ),
        )

    def _recommend_facility_slots(self, args, actor, settings, repo, access_token) -> ToolResult:
        facs = facility_service.list_facilities(
            repo, include_inactive=False, access_token=access_token
        )
        if not facs:
            return ToolResult(
                success=False,
                error_code="FACILITY_NOT_FOUND",
                message="No active facilities found.",
            )
        fid = args.get("facility_id")
        if not fid and args.get("facility_name"):
            needle = str(args["facility_name"]).lower()
            matched = next((f for f in facs if needle in f.name.lower()), None)
            fid = matched.id if matched else facs[0].id
        fid = str(fid or facs[0].id)
        target_d = (
            date.fromisoformat(args["date"])
            if args.get("date")
            else date.today() + timedelta(days=1)
        )
        avail = facility_service.get_facility_availability(fid, target_d, repo, access_token)
        open_slots = [s for s in avail.time_slots if s.available]
        recommended = [
            {
                "label": s.label,
                "start_at": s.start_at.isoformat(),
                "end_at": s.end_at.isoformat(),
            }
            for s in open_slots[:4]
        ]
        preview = ", ".join(item["label"] for item in recommended) or "none"
        return ToolResult(
            success=True,
            data={
                "facility_id": avail.facility.id,
                "facility_name": avail.facility.name,
                "date": avail.date,
                "capacity": avail.facility.capacity,
                "booking_charge": avail.facility.booking_charge,
                "open_slots_count": len(open_slots),
                "recommended_slots": recommended,
            },
            message=(
                f"Recommended slots for {avail.facility.name} on {avail.date}: {preview}."
                if recommended
                else f"No open slots available for {avail.facility.name} on {avail.date}."
            ),
        )

    def _create_booking(self, args, actor, settings, repo, access_token) -> ToolResult:
        raw_fid = str(args.get("facility_id") or "")
        facs = facility_service.list_facilities(
            repo, include_inactive=False, access_token=access_token
        )
        try:
            fac_uuid = UUID(raw_fid)
        except ValueError:
            matched = next(
                (f for f in facs if raw_fid and raw_fid.lower() in f.name.lower()),
                facs[0] if facs else None,
            )
            if matched is None:
                return ToolResult(
                    success=False,
                    error_code="FACILITY_NOT_FOUND",
                    message="No active facilities found for booking.",
                )
            fac_uuid = UUID(matched.id)

        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        start_raw = str(args.get("start_at") or f"{tomorrow}T14:00:00+00:00")
        end_raw = str(args.get("end_at") or f"{tomorrow}T15:00:00+00:00")
        payload = BookingCreate(
            facility_id=fac_uuid,
            start_at=datetime.fromisoformat(start_raw),
            end_at=datetime.fromisoformat(end_raw),
            purpose=args.get("purpose"),
        )
        booking = facility_service.create_booking(actor, payload, repo, access_token)
        return ToolResult(
            success=True,
            data=booking.model_dump(mode="json"),
            message=f"Booked {booking.facility_name or 'facility'} ({booking.status.value}).",
        )

    def _cancel_booking(self, args, actor, settings, repo, access_token) -> ToolResult:
        bid = str(args.get("booking_id") or "").strip()
        if not bid:
            listed = facility_service.list_bookings(actor, repo, limit=30, offset=0, access_token=access_token)
            needle = str(args.get("facility_name") or "").lower()
            candidate = next(
                (
                    b
                    for b in listed.items
                    if b.status in (BookingStatus.CONFIRMED, BookingStatus.PENDING_APPROVAL)
                    and (not needle or needle in (b.facility_name or "").lower())
                ),
                None,
            )
            if candidate is None:
                return ToolResult(
                    success=False,
                    error_code="BOOKING_NOT_FOUND",
                    message="No active booking found to cancel.",
                )
            bid = candidate.id

        cancelled = facility_service.cancel_booking(actor, bid, repo, access_token)
        return ToolResult(
            success=True,
            data=cancelled.model_dump(mode="json"),
            message=f"Booking {cancelled.id[:8]} ({cancelled.facility_name or 'facility'}) cancelled.",
        )

    def _get_resident_profile(self, args, actor, settings, repo, access_token) -> ToolResult:
        if actor.role.value == "resident":
            dash = resident_service.get_resident_dashboard(actor, repo, access_token)
            return ToolResult(
                success=True,
                data={
                    "profile": actor.model_dump(mode="json"),
                    "dashboard": dash.model_dump(mode="json"),
                },
                message=(
                    f"Profile loaded for {actor.display_name} ({len(actor.apartments)} unit(s), "
                    f"{dash.total_family_members} family member(s), {dash.upcoming_bookings} upcoming booking(s))."
                ),
            )
        return ToolResult(
            success=True,
            data={"profile": actor.model_dump(mode="json")},
            message=f"Loaded authenticated {actor.role.value} profile for {actor.display_name}.",
        )

    def _get_community_overview(self, args, actor, settings, repo, access_token) -> ToolResult:
        info = resident_service.get_community_info(repo, access_token)
        return ToolResult(
            success=True,
            data=info.model_dump(mode="json"),
            message=(
                f"Community overview: {len(info.notices)} notice(s), "
                f"{len(info.events)} upcoming event(s), {len(info.contacts)} contact(s)."
            ),
        )

    def _get_resident_bookings(self, args, actor, settings, repo, access_token) -> ToolResult:
        res = facility_service.list_bookings(actor, repo, limit=15, offset=0, access_token=access_token)
        upcoming = [b for b in res.items if b.status in (BookingStatus.CONFIRMED, BookingStatus.PENDING_APPROVAL)]
        return ToolResult(
            success=True,
            data={"total": res.total, "upcoming_count": len(upcoming), "items": [b.model_dump(mode="json") for b in res.items]},
            message=f"Retrieved {res.total} booking(s) ({len(upcoming)} upcoming/pending).",
        )

    def _get_resident_deliveries(self, args, actor, settings, repo, access_token) -> ToolResult:
        items = security_service.list_deliveries(actor, repo, access_token)
        pending = [d for d in items if d.status != DeliveryStatus.COLLECTED]
        return ToolResult(
            success=True,
            data={"total": len(items), "pending_collection": len(pending), "items": [d.model_dump(mode="json") for d in items]},
            message=f"Retrieved {len(items)} delivery record(s) ({len(pending)} awaiting collection).",
        )

    def _get_notifications(self, args, actor, settings, repo, access_token) -> ToolResult:
        res = notification_service.list_my_notifications(actor, repo, access_token)
        items = res.items
        category = args.get("category")
        if category:
            items = [n for n in items if n.category == str(category)]
        if args.get("unread_only"):
            items = [n for n in items if n.read_at is None]
        return ToolResult(
            success=True,
            data={
                "unread_count": res.unread_count,
                "items": [n.model_dump(mode="json") for n in items[:15]],
            },
            message=f"You have {res.unread_count} unread notification(s) across {len(res.items)} total alert(s).",
        )

    def _mark_notifications_read(self, args, actor, settings, repo, access_token) -> ToolResult:
        nid = args.get("notification_id")
        if nid:
            updated = notification_service.mark_notification_read(actor, str(nid), repo, access_token)
            return ToolResult(
                success=True,
                data=updated.model_dump(mode="json"),
                message=f"Marked notification '{updated.title}' as read.",
            )
        summary = notification_service.mark_all_notifications_read(actor, repo, access_token)
        return ToolResult(
            success=True,
            data=summary,
            message=f"Marked {summary.get('marked_read', 0)} unread notification(s) as read.",
        )

    def _notify_resident(self, args, actor, settings, repo, access_token) -> ToolResult:
        recipient_id = str(args.get("recipient_id") or actor.id)
        if recipient_id != actor.id and actor.role.value not in ("admin", "security", "maintenance"):
            return ToolResult(
                success=False,
                error_code="FORBIDDEN_ROLE",
                message="Residents may only trigger notifications for themselves.",
            )
        notif = notification_service.send_safe_notification(
            repo=repo,
            recipient_id=recipient_id,
            event_type=str(args.get("event_type") or "agent_notification"),
            title=str(args.get("title") or "Nestly Update"),
            body=str(args.get("body") or "Community assistant update recorded."),
            priority=str(args.get("priority") or "normal"),
            dedupe_key=args.get("dedupe_key"),
            access_token=access_token,
        )
        return ToolResult(
            success=True,
            data=notif.model_dump(mode="json") if notif else {"deduplicated": True},
            message="Notification dispatched cleanly." if notif else "Duplicate notification skipped.",
        )

    def _check_visitor_anomalies(self, args, actor, settings, repo, access_token) -> ToolResult:
        res = visitor_service.list_visitors(actor, repo, limit=100, offset=0, access_token=access_token)
        now = datetime.now(timezone.utc)
        overdue_inside = [
            v.model_dump(mode="json")
            for v in res.items
            if v.status.value == "checked_in" and v.expiry_at.replace(tzinfo=v.expiry_at.tzinfo or timezone.utc) < now
        ]
        rejected = [v.visitor_name for v in res.items if v.status.value == "rejected"]
        anomalies = []
        if overdue_inside:
            anomalies.append(f"{len(overdue_inside)} checked-in visitor(s) past expiry window")
        if len(rejected) >= 2:
            anomalies.append(f"{len(rejected)} rejected visitor attempt(s) logged")
        stale_deliveries = 0
        if actor.role.value in ("security", "admin"):
            try:
                deliveries = repo.list_deliveries(apartment_ids=None, limit=100, access_token=access_token)
                cutoff = now - timedelta(hours=24)
                stale_deliveries = sum(
                    1
                    for d in deliveries
                    if d.status in (DeliveryStatus.AT_GATE, DeliveryStatus.NOTIFIED)
                    and d.received_at.replace(tzinfo=d.received_at.tzinfo or timezone.utc) < cutoff
                )
                if stale_deliveries:
                    anomalies.append(f"{stale_deliveries} uncollected parcel(s) waiting >24h")
            except Exception:
                pass
        return ToolResult(
            success=True,
            data={
                "checked_records": len(res.items),
                "overdue_inside_count": len(overdue_inside),
                "rejected_count": len(rejected),
                "stale_deliveries_count": stale_deliveries,
                "anomalies": anomalies,
            },
            message=(
                "Anomalies detected: " + "; ".join(anomalies)
                if anomalies
                else f"Scanned {len(res.items)} visitor pass(es): no rule anomalies detected."
            ),
        )

    def _report_security_incident(self, args, actor, settings, repo, access_token) -> ToolResult:
        payload = SecurityAlertCreate(
            title=str(args.get("title") or "AI Security Incident Report"),
            description=str(args.get("description") or "Reported via Nestly Security Agent."),
            alert_type=AlertType(str(args.get("alert_type") or "suspicious_activity")),
            severity=AlertSeverity(str(args.get("severity") or "high")),
            location=str(args.get("location") or "Main Gate"),
        )
        alert = security_service.create_security_alert(actor, payload, repo, access_token)
        return ToolResult(
            success=True,
            data=alert.model_dump(mode="json"),
            message=f"Security incident '{alert.title}' logged ({alert.severity.value}).",
        )

    def _update_ticket_status(self, args, actor, settings, repo, access_token) -> ToolResult:
        raw_wo_id = str(args.get("work_order_id") or "").strip()
        target_status = WorkOrderStatus(str(args.get("status", "in_progress")))
        if not raw_wo_id:
            orders = maintenance_service.list_work_orders(
                actor, repo, limit=25, offset=0, access_token=access_token
            )
            desired_prev = (
                WorkOrderStatus.ASSIGNED
                if target_status == WorkOrderStatus.IN_PROGRESS
                else WorkOrderStatus.IN_PROGRESS
            )
            candidate = next(
                (wo for wo in orders.items if wo.status == desired_prev),
                next(
                    (
                        wo
                        for wo in orders.items
                        if wo.status in (WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS)
                    ),
                    None,
                ),
            )
            if candidate is None:
                return ToolResult(
                    success=False,
                    error_code="WORK_ORDER_NOT_FOUND",
                    message="No eligible active work order found to update.",
                )
            raw_wo_id = candidate.id

        wo = maintenance_service.update_work_order_status(
            actor=actor,
            work_order_id=raw_wo_id,
            payload=WorkOrderStatusUpdate(
                status=target_status,
                resolution_note=args.get("resolution_note"),
            ),
            repo=repo,
            access_token=access_token,
        )
        return ToolResult(
            success=True,
            data=wo.model_dump(mode="json"),
            message=f"Work order {wo.id[:8]} updated to {wo.status.value}.",
        )

    def _create_group_campaign(self, args, actor, settings, repo, access_token) -> ToolResult:
        camp = grocery_marketplace_service.create_campaign(
            actor=actor,
            payload=GroupCampaignCreate(
                product_id=UUID(str(args["product_id"])),
                title=args.get("title"),
                target_quantity=float(args["target_quantity"]) if args.get("target_quantity") else None,
                recommended_by_ai=True,
                ai_rationale=args.get("ai_rationale"),
            ),
            repo=repo,
            access_token=access_token,
        )
        return ToolResult(
            success=True,
            data=camp.model_dump(mode="json"),
            requires_human_approval=True,
            message=f"Created bulk group campaign {camp.campaign_reference}.",
        )
