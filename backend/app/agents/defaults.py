"""Canonical default definitions for Nestly's 6 specialist AI agents and 10 event-driven workflows."""

from __future__ import annotations

from typing import Any

DEFAULT_AI_AGENTS: list[dict[str, Any]] = [
    {
        "agent_key": "resident_agent",
        "display_name": "Resident Agent",
        "domain": "resident",
        "description": (
            "Understands resident natural-language queries, retrieves profile/bookings/orders, "
            "and triggers permitted workflows."
        ),
        "responsibilities": [
            "Understand natural-language resident requests",
            "Retrieve authorized resident profile, bookings, and grocery orders",
            "Explain community services and trigger permitted workflows",
        ],
        "enabled": True,
    },
    {
        "agent_key": "security_agent",
        "display_name": "Security Agent",
        "domain": "visitor",
        "description": (
            "Processes visitor registration, routes approval requests, tracks gate events, "
            "flags anomalies, and logs incident alerts."
        ),
        "responsibilities": [
            "Process visitor registration & identify host apartment",
            "Create visitor approval requests (never auto-approves entry)",
            "Detect unusual visitor activity & report security incidents",
        ],
        "enabled": True,
    },
    {
        "agent_key": "booking_agent",
        "display_name": "Booking Agent",
        "domain": "facility",
        "description": (
            "Handles natural-language facility discovery, real-time availability checks, "
            "slot recommendations, bookings, and cancellations."
        ),
        "responsibilities": [
            "Retrieve active community facilities & check live availability",
            "Recommend open time slots & create confirmed bookings",
            "Handle cancellations & booking reminder workflows",
        ],
        "enabled": True,
    },
    {
        "agent_key": "grocery_agent",
        "display_name": "Grocery Agent",
        "domain": "procurement",
        "description": (
            "Analyzes resident demand, aggregates bulk quantities with deterministic backend pricing, "
            "and requests admin approval for supplier orders."
        ),
        "responsibilities": [
            "Analyze grocery demand & recommend bulk purchase campaigns",
            "Aggregate quantities & calculate deterministic costs",
            "Request admin approval for bulk supplier purchases",
        ],
        "enabled": True,
    },
    {
        "agent_key": "maintenance_agent",
        "display_name": "Maintenance Agent",
        "domain": "maintenance",
        "description": (
            "Classifies maintenance complaints, assigns priority rules, recommends technicians, "
            "tracks work orders, and notifies residents."
        ),
        "responsibilities": [
            "Classify complaint categories & rule-based priority",
            "Recommend eligible technicians & manage assignments",
            "Monitor progress & notify residents upon completion",
        ],
        "enabled": True,
    },
    {
        "agent_key": "notification_agent",
        "display_name": "Notification Agent",
        "domain": "notification",
        "description": (
            "Routes workflow events to authorized recipients across in-app, Supabase Realtime, "
            "email, and push channels with deduplication."
        ),
        "responsibilities": [
            "Resolve role-scoped recipients & notification preferences",
            "Deliver in-app, Realtime, email & push notifications",
            "Prevent duplicate alerts via dedupe keys",
        ],
        "enabled": True,
    },
]

DEFAULT_WORKFLOW_DEFINITIONS: list[dict[str, Any]] = [
    {
        "workflow_key": "visitor_registered_wf",
        "name": "Visitor Registration & Host Approval",
        "trigger_event": "visitor_registered",
        "agent_key": "security_agent",
        "enabled": True,
        "steps_config": ["verify_host_apartment", "check_visitor_anomalies", "notify_host_resident"],
        "max_retries": 2,
    },
    {
        "workflow_key": "visitor_approved_wf",
        "name": "Visitor Approval Gate Notification",
        "trigger_event": "visitor_approved",
        "agent_key": "security_agent",
        "enabled": True,
        "steps_config": ["log_approval", "notify_security_gate"],
        "max_retries": 2,
    },
    {
        "workflow_key": "booking_created_wf",
        "name": "Booking Confirmation & Reminder",
        "trigger_event": "booking_created",
        "agent_key": "booking_agent",
        "enabled": True,
        "steps_config": ["send_booking_confirmation", "schedule_reminder"],
        "max_retries": 2,
    },
    {
        "workflow_key": "booking_cancelled_wf",
        "name": "Booking Cancellation Cleanup",
        "trigger_event": "booking_cancelled",
        "agent_key": "booking_agent",
        "enabled": True,
        "steps_config": ["release_slot", "notify_resident_cancellation"],
        "max_retries": 2,
    },
    {
        "workflow_key": "grocery_order_placed_wf",
        "name": "Grocery Order Fulfillment & Demand Scan",
        "trigger_event": "grocery_order_placed",
        "agent_key": "grocery_agent",
        "enabled": True,
        "steps_config": ["confirm_order_notification", "analyze_grocery_demand"],
        "max_retries": 2,
    },
    {
        "workflow_key": "group_purchase_target_reached_wf",
        "name": "Group Buy Bulk Approval Checkpoint",
        "trigger_event": "group_purchase_target_reached",
        "agent_key": "grocery_agent",
        "enabled": True,
        "steps_config": ["create_admin_approval_request", "notify_target_reached"],
        "max_retries": 2,
    },
    {
        "workflow_key": "complaint_submitted_wf",
        "name": "Complaint Triage & Technician Suggestion",
        "trigger_event": "complaint_submitted",
        "agent_key": "maintenance_agent",
        "enabled": True,
        "steps_config": ["classify_complaint", "recommend_technicians", "notify_resident"],
        "max_retries": 2,
    },
    {
        "workflow_key": "ticket_assigned_wf",
        "name": "Technician Dispatch Notification",
        "trigger_event": "ticket_assigned",
        "agent_key": "maintenance_agent",
        "enabled": True,
        "steps_config": ["notify_technician", "notify_resident"],
        "max_retries": 2,
    },
    {
        "workflow_key": "ticket_completed_wf",
        "name": "Maintenance Completion Confirmation",
        "trigger_event": "ticket_completed",
        "agent_key": "maintenance_agent",
        "enabled": True,
        "steps_config": ["notify_resident_confirmation"],
        "max_retries": 2,
    },
    {
        "workflow_key": "emergency_incident_reported_wf",
        "name": "Emergency Incident Escalation",
        "trigger_event": "emergency_incident_reported",
        "agent_key": "security_agent",
        "enabled": True,
        "steps_config": ["create_emergency_escalation", "notify_admins_urgent"],
        "max_retries": 2,
    },
]
