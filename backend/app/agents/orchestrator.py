"""Community Orchestrator and specialist agent workflows."""

from __future__ import annotations

import json
import re
import statistics
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from app.agents.registry import ToolRegistry, scrub_sensitive
from app.agents.state import AgentState, ToolResult
from app.core.config import Settings
from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.platform import (
    AgentExecuteRequest,
    AgentExecuteResponse,
    AgentExecutionStatus,
    AgentExecutionSummary,
    AgentMetricsResponse,
    AgentToolTrace,
)
from app.services.common import require_roles

MAX_RETRYABLE_ATTEMPTS = 2

DOMAIN_TO_AGENT = {
    "resident": "resident_agent",
    "maintenance": "maintenance_agent",
    "visitor": "visitor_agent",
    "procurement": "procurement_agent",
    "facility": "facility_agent",
    "notification": "notification_agent",
}

DOMAIN_TO_AGENT_KEY = {
    "resident": "resident_agent",
    "maintenance": "maintenance_agent",
    "visitor": "security_agent",
    "procurement": "grocery_agent",
    "facility": "booking_agent",
    "notification": "notification_agent",
}


class CommunityOrchestrator:
    """State-graph orchestrator routing user intent to allowlisted specialist tools."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self._registry = registry or ToolRegistry()

    def execute(
        self,
        actor: CurrentUserResponse,
        payload: AgentExecuteRequest,
        settings: Settings,
        repo: DataRepository,
        access_token: str | None = None,
    ) -> AgentExecuteResponse:
        state = AgentState(
            execution_id=str(uuid4()),
            actor_id=actor.id,
            actor_role=actor.role.value,
            user_request=payload.request.strip(),
        )

        # 1. Interpret intent & select domain/tool plan (Gemini + deterministic fallback)
        self._plan_workflow(state, actor, settings, repo, access_token)

        # 2. Enforce admin agent enable/disable switch from ai_agents
        agent_key = DOMAIN_TO_AGENT_KEY.get(state.domain)
        if agent_key:
            try:
                agent_cfg = repo.get_ai_agent(agent_key, access_token)
            except Exception:
                agent_cfg = None
            if agent_cfg is not None and not agent_cfg.enabled:
                now = datetime.now(timezone.utc)
                state.finished_at = now
                state.final_status = AgentExecutionStatus.BLOCKED
                state.final_response = (
                    f"[agent_guard: blocked] {agent_cfg.display_name} is disabled by administrator."
                )
                state.traces.append(
                    AgentToolTrace(
                        step=1,
                        agent=state.specialist_agent,
                        tool="agent_guard",
                        status="blocked",
                        input_summary={"agent_key": agent_key},
                        safe_result_summary={"message": state.final_response},
                        error_code="AGENT_DISABLED",
                        timestamp=now,
                    )
                )
                repo.record_agent_log(
                    execution_id=state.execution_id,
                    actor_id=actor.id,
                    agent=state.specialist_agent,
                    tool="agent_guard",
                    exec_status="blocked",
                    input_summary={"agent_key": agent_key},
                    safe_result_summary={"message": state.final_response},
                    error_code="AGENT_DISABLED",
                    started_at=state.started_at,
                    finished_at=now,
                    access_token=access_token,
                )
                try:
                    repo.record_agent_execution(
                        execution_id=state.execution_id,
                        actor_id=actor.id,
                        actor_role=actor.role.value,
                        domain=state.domain,
                        specialist_agent=state.specialist_agent,
                        intent=state.intent,
                        trigger_event=None,
                        llm_mode=state.llm_mode,
                        approval_state=state.approval_state,
                        exec_status=state.final_status.value,
                        summary=state.final_response,
                        duration_ms=0,
                        started_at=state.started_at,
                        finished_at=now,
                        access_token=access_token,
                    )
                except Exception:
                    pass
                return AgentExecuteResponse(
                    execution_id=state.execution_id,
                    actor_id=state.actor_id,
                    actor_role=state.actor_role,
                    domain=state.domain,
                    specialist_agent=state.specialist_agent,
                    intent=state.intent,
                    llm_mode=state.llm_mode,
                    approval_state=state.approval_state,
                    final_status=state.final_status,
                    final_response=state.final_response,
                    tool_traces=state.traces,
                    started_at=state.started_at,
                    finished_at=now,
                )

        # 3. Execute planned tool steps with bounded retries & idempotency
        self._execute_plan(state, actor, settings, repo, access_token, payload.idempotency_key)

        # 4. Verify tool results and produce grounded summary (never invent outcomes)
        self._finalize_state(state)

        finished_at = state.finished_at or datetime.now(timezone.utc)
        duration_ms = max(0, int((finished_at - state.started_at).total_seconds() * 1000))
        try:
            repo.record_agent_execution(
                execution_id=state.execution_id,
                actor_id=actor.id,
                actor_role=actor.role.value,
                domain=state.domain,
                specialist_agent=state.specialist_agent,
                intent=state.intent,
                trigger_event=None,
                llm_mode=state.llm_mode,
                approval_state=state.approval_state,
                exec_status=state.final_status.value,
                summary=state.final_response,
                duration_ms=duration_ms,
                started_at=state.started_at,
                finished_at=finished_at,
                access_token=access_token,
            )
        except Exception:
            pass

        return AgentExecuteResponse(
            execution_id=state.execution_id,
            actor_id=state.actor_id,
            actor_role=state.actor_role,
            domain=state.domain,
            specialist_agent=state.specialist_agent,
            intent=state.intent,
            llm_mode=state.llm_mode,
            approval_state=state.approval_state,
            final_status=state.final_status,
            final_response=state.final_response,
            tool_traces=state.traces,
            started_at=state.started_at,
            finished_at=finished_at,
        )

    def _plan_workflow(
        self,
        state: AgentState,
        actor: CurrentUserResponse,
        settings: Settings,
        repo: DataRepository,
        access_token: str | None,
    ) -> None:
        # Try Gemini planner if configured; fall back deterministically if absent or error
        api_key = settings.gemini_api_key.strip()
        if api_key and "your-" not in api_key:
            gemini_plan = self._try_gemini_plan(
                state.user_request, actor, api_key, repo, access_token
            )
            if gemini_plan is not None:
                state.domain = gemini_plan["domain"]
                state.specialist_agent = DOMAIN_TO_AGENT.get(state.domain, "orchestrator")
                state.intent = gemini_plan["intent"]
                state.plan = gemini_plan["steps"]
                state.llm_mode = "gemini"
                return

        self._deterministic_plan(state, actor, repo, access_token)

    def _try_gemini_plan(
        self,
        user_request: str,
        actor: CurrentUserResponse,
        api_key: str,
        repo: DataRepository,
        access_token: str | None = None,
    ) -> dict[str, Any] | None:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            allowed = ", ".join(self._registry.list_names())
            today_iso = date.today().isoformat()
            tomorrow_iso = (date.today() + timedelta(days=1)).isoformat()
            try:
                facs = repo.list_facilities(access_token)
                fac_hint = ", ".join(f"{f.name}={f.id}" for f in facs) or "none"
            except Exception:
                fac_hint = "unavailable"
            system_msg = (
                "You are Nestly's Community Orchestrator planner. "
                "Route the request to one domain: resident, maintenance, visitor, procurement, facility, or notification. "
                f"Pick 1-3 steps ONLY from these allowlisted tools: {allowed}. "
                f"Today UTC date is {today_iso}; tomorrow is {tomorrow_iso}. Facilities: {fac_hint}. "
                "IMPORTANT: AI cannot approve visitors or approve/commit bulk supplier purchases. "
                "Return JSON: {\"domain\": str, \"intent\": str, \"steps\": [{\"tool\": str, \"args\": object}]}."
            )
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"Actor role: {actor.role.value}\nRequest: {user_request}",
                config=types.GenerateContentConfig(
                    system_instruction=system_msg,
                    response_mime_type="application/json",
                    temperature=0.0,
                ),
            )
            parsed = json.loads(resp.text or "{}")
            domain = parsed.get("domain")
            steps = parsed.get("steps")
            if domain not in DOMAIN_TO_AGENT or not isinstance(steps, list) or not steps:
                return None
            # Validate tool names exist in allowlist; reject hallucinated tools
            for st in steps:
                if not isinstance(st, dict) or self._registry.get(str(st.get("tool"))) is None:
                    return None
            return {
                "domain": domain,
                "intent": str(parsed.get("intent") or f"{domain}_workflow"),
                "steps": [
                    {"tool": str(st["tool"]), "args": dict(st.get("args") or {})}
                    for st in steps[:3]
                ],
            }
        except Exception:
            return None

    @staticmethod
    def _parse_target_date(text: str) -> str:
        iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
        if iso_match:
            return iso_match.group(1)
        if "day after tomorrow" in text:
            return (date.today() + timedelta(days=2)).isoformat()
        if "today" in text:
            return date.today().isoformat()
        return (date.today() + timedelta(days=1)).isoformat()

    @staticmethod
    def _infer_complaint_category_and_priority(text: str) -> tuple[str, str]:
        if any(w in text for w in ("leak", "pipe", "sink", "water", "drain", "clog", "tap")):
            cat = "plumbing"
        elif any(w in text for w in ("light", "power", "flicker", "wire", "outlet", "switch", "breaker")):
            cat = "electrical"
        elif any(w in text for w in ("ac", "hvac", "cooling", "heating", "thermostat", "vent")):
            cat = "hvac"
        elif any(w in text for w in ("clean", "trash", "garbage", "sweep", "spill", "sanit")):
            cat = "cleaning"
        elif any(w in text for w in ("elevator", "lift")):
            cat = "elevator"
        elif any(w in text for w in ("lock", "cctv", "intercom", "alarm", "gate")):
            cat = "security"
        elif any(w in text for w in ("lobby", "hallway", "park", "corridor", "gym", "pool")):
            cat = "common_area"
        else:
            cat = "other"

        if any(w in text for w in ("fire", "smoke", "gas", "spark", "flood", "stuck in elevator", "no power", "urgent", "emergency")):
            priority = "urgent"
        elif any(w in text for w in ("leak", "broken", "burst", "blocked", "not working", "clog")):
            priority = "high"
        elif any(w in text for w in ("minor", "paint", "bulb", "cosmetic")):
            priority = "low"
        else:
            priority = "medium"
        return cat, priority

    def _deterministic_plan(
        self,
        state: AgentState,
        actor: CurrentUserResponse,
        repo: DataRepository,
        access_token: str | None,
    ) -> None:
        text = state.user_request.lower()
        state.llm_mode = "deterministic_fallback"

        # Notification Agent intent
        if any(w in text for w in ("notification", "unread alert", "my alert", "check alert", "mark alerts read", "notify me", "remind me")):
            state.domain = "notification"
            state.specialist_agent = "notification_agent"
            if "mark" in text and "read" in text:
                state.intent = "mark_notifications_read"
                state.plan = [{"tool": "mark_notifications_read", "args": {}}]
                return
            if any(w in text for w in ("notify me", "send notification", "remind me")):
                state.intent = "notify_resident"
                state.plan = [
                    {
                        "tool": "notify_resident",
                        "args": {
                            "title": "Nestly Reminder",
                            "body": state.user_request[:240],
                            "event_type": "agent_notification",
                        },
                    }
                ]
                return
            state.intent = "get_notifications"
            state.plan = [{"tool": "get_notifications", "args": {"unread_only": "unread" in text}}]
            return

        # Visitor & security intent
        if any(w in text for w in ("visitor", "guest", "gate", "entry", "delivery person", "anomal", "incident", "suspicious", "emergency")):
            state.domain = "visitor"
            state.specialist_agent = "visitor_agent"
            if any(w in text for w in ("anomal", "unusual", "suspicious scan", "gate scan")):
                state.intent = "check_visitor_anomalies"
                state.plan = [{"tool": "check_visitor_anomalies", "args": {}}]
                return
            if any(w in text for w in ("incident", "emergency", "report suspicious")):
                state.intent = "report_security_incident"
                state.plan = [
                    {
                        "tool": "report_security_incident",
                        "args": {
                            "title": "Security Alert via AI Agent",
                            "description": state.user_request[:300],
                            "alert_type": "emergency" if "emergency" in text else "suspicious_activity",
                            "severity": "critical" if "emergency" in text else "high",
                            "location": "Community Gate",
                        },
                    }
                ]
                return
            if any(w in text for w in ("approve", "allow entry", "grant entry")):
                state.intent = "attempt_visitor_approval"
                # Deliberately routes to non-allowlisted / blocked check to prove AI cannot approve!
                state.plan = [{"tool": "approve_visitor_by_ai", "args": {"request": state.user_request}}]
                return
            if any(w in text for w in ("register", "expecting", "add visitor", "pass for")):
                name_match = re.search(r"(?:visitor|guest|for)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", state.user_request)
                visitor_name = name_match.group(1) if name_match else "Expected Guest"
                apts = repo.list_apartments(None, access_token)
                matched_apt = next(
                    (a for a in apts if a.unit_number.lower() in text),
                    None,
                )
                resolved_apt_id = (
                    matched_apt.id
                    if matched_apt
                    else (actor.apartments[0].id if actor.apartments else (apts[0].id if apts else ""))
                )
                vis_cat = (
                    "delivery"
                    if any(w in text for w in ("deliver", "package", "parcel", "courier"))
                    else ("cab" if any(w in text for w in ("cab", "taxi")) else "guest")
                )
                state.intent = "register_visitor"
                state.plan = [
                    {"tool": "get_host_resident", "args": {"apartment_id": resolved_apt_id}},
                    {
                        "tool": "register_visitor",
                        "args": {
                            "host_apartment_id": resolved_apt_id,
                            "visitor_name": visitor_name,
                            "visitor_category": vis_cat,
                            "purpose": state.user_request[:120],
                        },
                    },
                ]
                return
            state.intent = "check_visitor_status"
            state.plan = [{"tool": "get_visitor_status", "args": {}}]
            return

        # Grocery & procurement intent
        if any(
            w in text
            for w in (
                "grocery",
                "vendor",
                "quote",
                "tomato",
                "rice",
                "milk",
                "bread",
                "bakery",
                "egg",
                "apple",
                "banana",
                "coffee",
                "procurement",
                "group order",
                "group buy",
                "group purchase",
                "campaign",
                "bulk",
                "demand",
            )
        ):
            state.domain = "procurement"
            state.specialist_agent = "procurement_agent"
            if any(w in text for w in ("recommend", "launch", "create")) and any(
                w in text for w in ("group", "campaign", "bulk")
            ):
                state.intent = "recommend_group_purchases"
                state.plan = [
                    {"tool": "analyze_grocery_demand", "args": {}},
                    {"tool": "recommend_group_purchases", "args": {}},
                ]
                return
            if any(w in text for w in ("analyze", "demand", "bulk")):
                state.intent = "analyze_grocery_demand"
                state.plan = [
                    {"tool": "analyze_grocery_demand", "args": {}},
                    {"tool": "calculate_group_quantity", "args": {}},
                ]
                return
            if "join" in text and any(w in text for w in ("group", "campaign", "bulk")):
                qty_match = re.search(r"(\d+(?:\.\d+)?)", text)
                qty = float(qty_match.group(1)) if qty_match else 1.0
                state.intent = "join_group_purchase"
                state.plan = [{"tool": "join_group_purchase", "args": {"quantity": qty}}]
                return
            if any(w in text for w in ("compare", "vendor", "price", "quote")):
                state.intent = "compare_vendor_prices"
                state.plan = [
                    {"tool": "calculate_group_quantity", "args": {}},
                    {"tool": "compare_vendor_prices", "args": {}},
                ]
                return
            if any(w in text for w in ("need", "order", "request", "buy")):
                qty_match = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|liter|l|pack|dozen|pcs)", text)
                qty = float(qty_match.group(1)) if qty_match else 2.0
                unit = qty_match.group(2) if qty_match else "kg"
                item_map = {
                    "tomato": "Organic Tomatoes",
                    "rice": "Basmati Rice",
                    "bread": "Sourdough Bread",
                    "milk": "Organic Whole Milk",
                    "egg": "Farm Eggs",
                    "apple": "Fresh Apples",
                    "banana": "Organic Bananas",
                    "coffee": "Ground Coffee",
                }
                item = next((label for kw, label in item_map.items() if kw in text), "Groceries")
                state.intent = "submit_grocery_request"
                state.plan = [
                    {
                        "tool": "submit_grocery_request",
                        "args": {
                            "product": item,
                            "quantity": qty,
                            "unit": unit,
                            "requested_for": (date.today() + timedelta(days=2)).isoformat(),
                        },
                    },
                    {"tool": "compare_vendor_prices", "args": {"product": item}},
                ]
                return
            state.intent = "list_procurement"
            state.plan = [{"tool": "get_resident_orders", "args": {}}]
            return

        # Resident bookings lookup (without booking/cancelling actions)
        if any(w in text for w in ("my booking", "my reservation", "upcoming booking")) and not any(
            w in text for w in ("cancel", "book ", "reserve")
        ):
            state.domain = "resident"
            state.specialist_agent = "resident_agent"
            state.intent = "get_resident_bookings"
            state.plan = [{"tool": "get_resident_bookings", "args": {}}]
            return

        # Facility booking intent
        if any(w in text for w in ("book", "reserve", "facility", "tennis", "clubhouse", "hall", "badminton", "gym", "pool", "pod", "slot", "availability")):
            state.domain = "facility"
            state.specialist_agent = "facility_agent"
            facs = repo.list_facilities(include_inactive=False, access_token=access_token)
            matched_fac = next(
                (f for f in facs if any(tok in text for tok in f.name.lower().split() if len(tok) > 2)),
                facs[0] if facs else None,
            )
            target_day = self._parse_target_date(text)

            if "cancel" in text:
                state.intent = "cancel_booking"
                args = {"facility_name": matched_fac.name} if matched_fac else {}
                state.plan = [{"tool": "cancel_booking", "args": args}]
                return

            if any(w in text for w in ("recommend", "available", "slot", "availability", "check")):
                state.intent = "recommend_facility_slots"
                args = (
                    {"facility_id": matched_fac.id, "date": target_day}
                    if matched_fac
                    else {"date": target_day}
                )
                state.plan = [
                    {"tool": "list_facilities", "args": {}},
                    {"tool": "recommend_facility_slots", "args": args},
                ]
                return

            if any(w in text for w in ("book", "reserve")) and matched_fac is not None:
                time_match = re.search(r"(\d{1,2}):(\d{2})\s*[-–to]+\s*(\d{1,2}):(\d{2})", text)
                if time_match:
                    sh, sm, eh, em = time_match.groups()
                    start_iso = f"{target_day}T{int(sh):02d}:{sm}:00+00:00"
                    end_iso = f"{target_day}T{int(eh):02d}:{em}:00+00:00"
                else:
                    start_iso = f"{target_day}T14:00:00+00:00"
                    end_iso = f"{target_day}T15:00:00+00:00"
                state.intent = "create_booking"
                state.plan = [
                    {"tool": "check_facility_availability", "args": {"facility_id": matched_fac.id, "date": target_day}},
                    {
                        "tool": "create_booking",
                        "args": {
                            "facility_id": matched_fac.id,
                            "start_at": start_iso,
                            "end_at": end_iso,
                            "purpose": "Booked via Nestly Concierge",
                        },
                    },
                ]
                return

            state.intent = "check_facility_availability"
            args = {"facility_id": matched_fac.id, "date": target_day} if matched_fac else {"date": target_day}
            state.plan = [
                {"tool": "list_facilities", "args": {}},
                {"tool": "check_facility_availability", "args": args},
            ]
            return

        # Resident general profile, deliveries & community info intent
        if any(w in text for w in ("profile", "family", "deliveries", "package", "parcel", "community notice", "community event", "contact", "community service", "help me", "what can you do")):
            state.domain = "resident"
            state.specialist_agent = "resident_agent"
            if any(w in text for w in ("deliveries", "package", "parcel")):
                state.intent = "get_resident_deliveries"
                state.plan = [{"tool": "get_resident_deliveries", "args": {}}]
                return
            if any(w in text for w in ("notice", "event", "contact", "service")):
                state.intent = "get_community_overview"
                state.plan = [{"tool": "get_community_overview", "args": {}}]
                return
            state.intent = "get_resident_profile"
            state.plan = [{"tool": "get_resident_profile", "args": {}}]
            return

        # Default: Maintenance & complaints
        state.domain = "maintenance"
        state.specialist_agent = "maintenance_agent"
        if any(w in text for w in ("assign", "dispatch")) and "technician" in text:
            state.intent = "assign_technician"
            state.plan = [
                {"tool": "get_available_technicians", "args": {}},
                {"tool": "assign_technician", "args": {}},
            ]
            return
        if any(w in text for w in ("work order", "ticket")) and any(
            w in text for w in ("in progress", "in_progress", "resolved", "resolve", "complete", "start")
        ):
            next_st = "resolved" if any(w in text for w in ("resolved", "resolve", "complete")) else "in_progress"
            state.intent = "update_ticket_status"
            state.plan = [
                {
                    "tool": "update_ticket_status",
                    "args": {
                        "status": next_st,
                        "resolution_note": "Completed via Nestly Maintenance Agent" if next_st == "resolved" else None,
                    },
                }
            ]
            return
        if any(w in text for w in ("technician", "eligible", "mechanic", "plumber")):
            state.intent = "find_eligible_technicians"
            state.plan = [{"tool": "get_available_technicians", "args": {}}]
            return
        if any(w in text for w in ("show", "list", "view", "check", "my complaints", "work order", "assigned", "status")) and not any(
            w in text for w in ("submit", "report", "leak", "broken", "flicker", "clog", "repair", "not working")
        ):
            if actor.role == UserRole.MAINTENANCE or "work order" in text or "assigned" in text:
                state.intent = "list_work_orders"
                state.plan = [{"tool": "get_work_orders", "args": {}}]
                return
            state.intent = "list_complaints"
            state.plan = [{"tool": "get_complaint", "args": {}}]
            return
        if any(w in text for w in ("leak", "broken", "flicker", "clog", "repair", "issue", "complaint", "not working", "ac", "elevator", "trash", "lift")) and actor.role == UserRole.RESIDENT:
            cat, priority = self._infer_complaint_category_and_priority(text)
            state.intent = "submit_and_classify_complaint"
            desc = state.user_request if len(state.user_request) >= 10 else f"Maintenance issue: {state.user_request}"
            state.plan = [
                {"tool": "create_complaint", "args": {"category": cat, "description": desc, "priority": priority}},
            ]
            return

        if actor.role == UserRole.MAINTENANCE:
            state.intent = "list_work_orders"
            state.plan = [{"tool": "get_work_orders", "args": {}}]
            return

        state.intent = "list_complaints"
        state.plan = [{"tool": "get_complaint", "args": {}}]

    def _execute_plan(
        self,
        state: AgentState,
        actor: CurrentUserResponse,
        settings: Settings,
        repo: DataRepository,
        access_token: str | None,
        idempotency_key: str | None,
    ) -> None:
        for idx, step in enumerate(state.plan, start=1):
            tool_name = step["tool"]
            args = dict(step.get("args") or {})
            # Chain complaint_id if created in previous step and missing
            if tool_name == "classify_complaint" and "complaint_id" not in args and state.results:
                prev_data = state.results[-1].data
                if isinstance(prev_data, dict) and "id" in prev_data:
                    args["complaint_id"] = prev_data["id"]

            result: ToolResult | None = None
            attempts = 0
            while attempts <= MAX_RETRYABLE_ATTEMPTS:
                attempts += 1
                result = self._registry.execute(
                    tool_name=tool_name,
                    args=args,
                    actor=actor,
                    settings=settings,
                    repo=repo,
                    access_token=access_token,
                    idempotency_key=idempotency_key,
                )
                if result.success or not result.retryable:
                    break

            assert result is not None
            state.results.append(result)
            if result.requires_human_approval:
                state.approval_state = "pending_human_approval"

            trace_status = (
                "pending_approval"
                if (result.success and result.requires_human_approval)
                else (
                    "completed"
                    if result.success
                    else (
                        "blocked"
                        if result.error_code
                        in {
                            "TOOL_NOT_ALLOWLISTED",
                            "FORBIDDEN_ROLE",
                            "APARTMENT_ACCESS_DENIED",
                            "VISITOR_NOT_AUTHORIZED",
                            "ORDER_NOT_APPROVED",
                        }
                        else "failed"
                    )
                )
            )
            now = datetime.now(timezone.utc)
            safe_input = scrub_sensitive(args)
            safe_output: dict[str, Any] = {"message": result.message, "success": result.success}
            if isinstance(result.data, dict):
                if "id" in result.data:
                    safe_output["entity_id"] = str(result.data["id"])
                for preview_key in (
                    "facility_name",
                    "date",
                    "open_slots_count",
                    "recommended_slots",
                    "unread_count",
                    "anomalies",
                    "suggested_category",
                    "suggested_priority",
                    "campaign_reference",
                ):
                    if preview_key in result.data:
                        safe_output[preview_key] = result.data[preview_key]
            safe_output = scrub_sensitive(safe_output)

            state.traces.append(
                AgentToolTrace(
                    step=idx,
                    agent=state.specialist_agent,
                    tool=tool_name,
                    status=trace_status,
                    input_summary=safe_input,
                    safe_result_summary=safe_output,
                    error_code=result.error_code,
                    timestamp=now,
                )
            )
            repo.record_agent_log(
                execution_id=state.execution_id,
                actor_id=actor.id,
                agent=state.specialist_agent,
                tool=tool_name,
                exec_status=trace_status,
                input_summary=safe_input,
                safe_result_summary=safe_output,
                error_code=result.error_code,
                idempotency_key=idempotency_key,
                started_at=state.started_at,
                finished_at=now,
                access_token=access_token,
            )

            # Follow-up advisory classification when a complaint was just created
            has_next_classify = idx < len(state.plan) and state.plan[idx].get("tool") == "classify_complaint"
            if (
                tool_name == "create_complaint"
                and not has_next_classify
                and result.success
                and isinstance(result.data, dict)
            ):
                cid = result.data.get("id")
                if cid:
                    cls_res = self._registry.execute(
                        tool_name="classify_complaint",
                        args={"complaint_id": cid},
                        actor=actor,
                        settings=settings,
                        repo=repo,
                        access_token=access_token,
                    )
                    state.results.append(cls_res)
                    cls_now = datetime.now(timezone.utc)
                    state.traces.append(
                        AgentToolTrace(
                            step=idx + 1,
                            agent=state.specialist_agent,
                            tool="classify_complaint",
                            status="completed" if cls_res.success else "failed",
                            input_summary={"complaint_id": str(cid)},
                            safe_result_summary={"message": cls_res.message},
                            error_code=cls_res.error_code,
                            timestamp=cls_now,
                        )
                    )
                    repo.record_agent_log(
                        execution_id=state.execution_id,
                        actor_id=actor.id,
                        agent=state.specialist_agent,
                        tool="classify_complaint",
                        exec_status="completed" if cls_res.success else "failed",
                        input_summary={"complaint_id": str(cid)},
                        safe_result_summary={"message": cls_res.message},
                        error_code=cls_res.error_code,
                        started_at=state.started_at,
                        finished_at=cls_now,
                        access_token=access_token,
                    )

            if not result.success:
                break

    def _finalize_state(self, state: AgentState) -> None:
        state.finished_at = datetime.now(timezone.utc)
        if not state.results:
            state.final_status = AgentExecutionStatus.FAILED
            state.final_response = "No tools were executed."
            return

        if any(t.status == "blocked" for t in state.traces):
            state.final_status = AgentExecutionStatus.BLOCKED
        elif any(not r.success for r in state.results):
            state.final_status = AgentExecutionStatus.FAILED
        elif state.approval_state == "pending_human_approval":
            state.final_status = AgentExecutionStatus.PENDING_APPROVAL
        else:
            state.final_status = AgentExecutionStatus.COMPLETED

        verified_lines = [
            f"[{t.tool}: {t.status}] {t.safe_result_summary.get('message', '')}"
            for t in state.traces
        ]
        state.final_response = " | ".join(verified_lines)


def get_execution_traces(
    actor: CurrentUserResponse,
    execution_id: str | None,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[AgentExecutionSummary]:
    """List agent execution logs scoped to the actor (or all for admin)."""
    scoped_actor = None if actor.role == UserRole.ADMIN else actor.id
    logs = repo.list_agent_logs(
        actor_id=scoped_actor,
        execution_id=execution_id,
        limit=100,
        access_token=access_token,
    )
    if execution_id and not logs and actor.role != UserRole.ADMIN:
        # Check if execution exists under another user -> 403
        all_for_exec = repo.list_agent_logs(
            actor_id=None, execution_id=execution_id, limit=1, access_token=access_token
        )
        if all_for_exec:
            raise ApiError(
                status_code=403,
                detail="You are not authorized to view another user's agent execution trace.",
                error_code="EXECUTION_ACCESS_DENIED",
            )
    return logs


def compute_agent_metrics(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> AgentMetricsResponse:
    """Compute Section 10 evaluation metrics from persisted agent execution logs."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can view evaluation metrics.")
    logs = repo.list_agent_logs(actor_id=None, execution_id=None, limit=500, access_token=access_token)

    by_exec: dict[str, list[AgentExecutionSummary]] = {}
    for row in logs:
        by_exec.setdefault(row.execution_id, []).append(row)

    total_execs = len(by_exec)
    completed = 0
    pending = 0
    blocked = 0
    failed = 0
    latencies_ms: list[float] = []

    for rows in by_exec.values():
        statuses = {r.status for r in rows}
        if "blocked" in statuses:
            blocked += 1
        elif "failed" in statuses:
            failed += 1
        elif "pending_approval" in statuses:
            pending += 1
        else:
            completed += 1
        starts = [r.started_at for r in rows]
        ends = [r.finished_at or r.started_at for r in rows]
        if starts and ends:
            latencies_ms.append(max(0.0, (max(ends) - min(starts)).total_seconds() * 1000.0))

    total_tools = len(logs)
    successful_tools = sum(1 for r in logs if r.status in ("completed", "pending_approval"))
    completion_rate = round(((completed + pending) / total_execs) * 100.0, 2) if total_execs else 0.0
    tool_success_rate = round((successful_tools / total_tools) * 100.0, 2) if total_tools else 0.0
    median_ms = round(statistics.median(latencies_ms), 2) if latencies_ms else 0.0

    return AgentMetricsResponse(
        total_executions=total_execs,
        completed_count=completed,
        pending_approval_count=pending,
        blocked_count=blocked,
        failed_count=failed,
        workflow_completion_rate=completion_rate,
        tool_execution_success_rate=tool_success_rate,
        approval_enforcement_blocks=blocked,
        median_latency_ms=median_ms,
    )
