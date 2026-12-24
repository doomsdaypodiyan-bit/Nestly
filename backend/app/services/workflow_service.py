"""Event-driven workflow automation engine and human approval checkpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from fastapi import BackgroundTasks, status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.platform import (
    AIControlCenterDashboardResponse,
    AIAgentResponse,
    ApprovalDecisionPayload,
    ApprovalRequestResponse,
    ApprovalRequestType,
    ApprovalStatus,
    WorkflowDefinitionResponse,
    WorkflowExecutionResponse,
    WorkflowStatus,
    WorkflowTriggerEvent,
    WorkflowTriggerRequest,
)
from app.services.common import require_roles
from app.services.notification_service import send_safe_notification

WORKFLOW_BLUEPRINTS: dict[str, dict[str, Any]] = {
    WorkflowTriggerEvent.VISITOR_REGISTERED.value: {
        "workflow_key": "visitor_registered_wf",
        "name": "Visitor Registration & Host Approval",
        "agent_key": "security_agent",
        "steps": [
            ("Verify host apartment & visitor anomaly scan", "agent_check", "check_visitor_anomalies"),
            ("Create host resident approval checkpoint", "approval_checkpoint", "create_visitor_request"),
            ("Notify host resident for explicit approval", "notify", "notify_resident"),
        ],
    },
    WorkflowTriggerEvent.VISITOR_APPROVED.value: {
        "workflow_key": "visitor_approved_wf",
        "name": "Visitor Approval Gate Notification",
        "agent_key": "security_agent",
        "steps": [
            ("Verify resident approval timestamp", "validate", "get_visitor_status"),
            ("Alert security desk gate ready for entry", "notify", "notify_resident"),
        ],
    },
    WorkflowTriggerEvent.BOOKING_CREATED.value: {
        "workflow_key": "booking_created_wf",
        "name": "Booking Confirmation & Reminder",
        "agent_key": "booking_agent",
        "steps": [
            ("Verify confirmed reservation window", "validate", "check_facility_availability"),
            ("Send booking confirmation & schedule reminder", "notify", "notify_resident"),
        ],
    },
    WorkflowTriggerEvent.BOOKING_CANCELLED.value: {
        "workflow_key": "booking_cancelled_wf",
        "name": "Booking Cancellation Cleanup",
        "agent_key": "booking_agent",
        "steps": [
            ("Release facility slot & refresh calendar", "update_record", "check_facility_availability"),
            ("Deliver cancellation confirmation notice", "notify", "notify_resident"),
        ],
    },
    WorkflowTriggerEvent.GROCERY_ORDER_PLACED.value: {
        "workflow_key": "grocery_order_placed_wf",
        "name": "Grocery Order Fulfillment & Demand Scan",
        "agent_key": "grocery_agent",
        "steps": [
            ("Confirm grocery order receipt", "notify", "notify_resident"),
            ("Analyze community demand for bulk opportunities", "agent_tool", "analyze_grocery_demand"),
        ],
    },
    WorkflowTriggerEvent.GROUP_PURCHASE_TARGET_REACHED.value: {
        "workflow_key": "group_purchase_target_reached_wf",
        "name": "Group Buy Bulk Approval Checkpoint",
        "agent_key": "grocery_agent",
        "steps": [
            ("Aggregate bulk participant quantities", "calculate", "calculate_bulk_quantity"),
            ("Request explicit administrator approval for supplier purchase", "approval_checkpoint", "create_group_campaign"),
        ],
    },
    WorkflowTriggerEvent.COMPLAINT_SUBMITTED.value: {
        "workflow_key": "complaint_submitted_wf",
        "name": "Complaint Triage & Technician Suggestion",
        "agent_key": "maintenance_agent",
        "steps": [
            ("Classify complaint category & rule-based priority", "agent_tool", "classify_complaint"),
            ("Rank eligible maintenance technicians", "agent_tool", "get_available_technicians"),
            ("Confirm submission to resident", "notify", "notify_resident"),
        ],
    },
    WorkflowTriggerEvent.TICKET_ASSIGNED.value: {
        "workflow_key": "ticket_assigned_wf",
        "name": "Technician Dispatch Notification",
        "agent_key": "maintenance_agent",
        "steps": [
            ("Verify technician assignment record", "validate", "assign_technician"),
            ("Notify resident & assigned technician", "notify", "notify_resident"),
        ],
    },
    WorkflowTriggerEvent.TICKET_COMPLETED.value: {
        "workflow_key": "ticket_completed_wf",
        "name": "Maintenance Completion Confirmation",
        "agent_key": "maintenance_agent",
        "steps": [
            ("Record resolution status check", "validate", "update_ticket_status"),
            ("Notify resident to confirm repair closure", "notify", "notify_resident"),
        ],
    },
    WorkflowTriggerEvent.EMERGENCY_INCIDENT_REPORTED.value: {
        "workflow_key": "emergency_incident_reported_wf",
        "name": "Emergency Incident Escalation",
        "agent_key": "security_agent",
        "steps": [
            ("Create critical incident escalation request", "approval_checkpoint", "report_security_incident"),
            ("Dispatch urgent alerts to admins & security desk", "notify", "notify_resident"),
        ],
    },
}


def _execute_workflow_steps(
    wf_exec: WorkflowExecutionResponse,
    actor_id: str,
    simulate_failure: bool,
    repo: DataRepository,
    access_token: str | None = None,
) -> WorkflowExecutionResponse:
    bp = WORKFLOW_BLUEPRINTS.get(wf_exec.trigger_event)
    if bp is None:
        return repo.update_workflow_execution(
            wf_exec.id,
            WorkflowStatus.FAILED,
            error_message=f"Unknown trigger event '{wf_exec.trigger_event}'.",
            finished=True,
            access_token=access_token,
        ) or wf_exec

    agent_key = bp["agent_key"]
    waiting_approval = False
    ctx = wf_exec.context or {}

    for idx, (step_name, action_type, tool_name) in enumerate(bp["steps"], start=1):
        started = datetime.now(timezone.utc)
        if simulate_failure and idx == 1:
            repo.create_workflow_step(
                workflow_execution_id=wf_exec.id,
                step_order=idx,
                step_name=step_name,
                action_type=action_type,
                agent_key=agent_key,
                tool_name=tool_name,
                step_status="failed",
                input_summary={"entity_id": wf_exec.entity_id, "trigger": wf_exec.trigger_event},
                output_summary={},
                error_message="Simulated transient step failure (eligible for retry).",
                duration_ms=5,
                finished=True,
                access_token=access_token,
            )
            return repo.update_workflow_execution(
                wf_exec.id,
                WorkflowStatus.FAILED,
                error_message="Step 1 failed: Simulated transient step failure.",
                finished=True,
                access_token=access_token,
            ) or wf_exec

        output_summary: dict[str, Any] = {"ok": True, "entity_id": wf_exec.entity_id}
        step_status = "completed"

        if action_type == "approval_checkpoint":
            step_status = "waiting_approval"
            waiting_approval = True
            if wf_exec.trigger_event == WorkflowTriggerEvent.GROUP_PURCHASE_TARGET_REACHED.value:
                req_type = ApprovalRequestType.SUPPLIER_BULK_PURCHASE
                assigned_role = "admin"
                target_user_id = None
                title = f"Approve Bulk Supplier Purchase ({ctx.get('campaign_reference', wf_exec.entity_id)})"
                desc = f"Group purchase reached target quantity ({ctx.get('current_quantity', '')} {ctx.get('unit', '')}). Explicit admin approval required."
            elif wf_exec.trigger_event == WorkflowTriggerEvent.EMERGENCY_INCIDENT_REPORTED.value:
                req_type = ApprovalRequestType.EMERGENCY_ESCALATION
                assigned_role = "admin"
                target_user_id = None
                title = f"Emergency Incident Escalation: {ctx.get('title', wf_exec.entity_id)}"
                desc = f"Severity {ctx.get('severity', 'high')} at {ctx.get('location', 'community')}."
            else:
                req_type = ApprovalRequestType.VISITOR_HOST_APPROVAL
                assigned_role = "resident"
                target_user_id = ctx.get("host_resident_id")
                title = f"Host Approval Required: {ctx.get('visitor_name', 'Visitor')}"
                desc = "Explicit host resident approval is required before security check-in."

            ap = repo.create_approval_request(
                workflow_execution_id=wf_exec.id,
                request_type=req_type,
                entity_type=wf_exec.entity_type,
                entity_id=wf_exec.entity_id,
                title=title,
                description=desc,
                requested_by=actor_id,
                assigned_role=assigned_role,
                target_user_id=target_user_id,
                metadata={"trigger_event": wf_exec.trigger_event, **ctx},
                access_token=access_token,
            )
            output_summary["approval_request_id"] = ap.id

        elif action_type == "notify":
            recipient = str(ctx.get("notify_recipient_id") or actor_id)
            if not ctx.get("skip_notify"):
                priority = (
                    "urgent"
                    if wf_exec.trigger_event == WorkflowTriggerEvent.EMERGENCY_INCIDENT_REPORTED.value
                    else "normal"
                )
                send_safe_notification(
                    repo=repo,
                    recipient_id=recipient,
                    event_type=wf_exec.trigger_event,
                    title=str(ctx.get("notify_title") or bp["name"]),
                    body=str(ctx.get("notify_body") or f"Workflow executed for {wf_exec.entity_type} {wf_exec.entity_id}."),
                    priority=priority,
                    dedupe_key=f"wf:{wf_exec.id}:{idx}:{recipient}",
                    access_token=access_token,
                )
            output_summary["notified_recipient"] = recipient

        dur = max(1, int((datetime.now(timezone.utc) - started).total_seconds() * 1000))
        repo.create_workflow_step(
            workflow_execution_id=wf_exec.id,
            step_order=idx,
            step_name=step_name,
            action_type=action_type,
            agent_key=agent_key,
            tool_name=tool_name,
            step_status=step_status,
            input_summary={"entity_type": wf_exec.entity_type, "entity_id": wf_exec.entity_id},
            output_summary=output_summary,
            duration_ms=dur,
            finished=True,
            access_token=access_token,
        )

    final_st = WorkflowStatus.WAITING_APPROVAL if waiting_approval else WorkflowStatus.COMPLETED
    updated = repo.update_workflow_execution(
        wf_exec.id,
        final_st,
        error_message=None,
        finished=not waiting_approval,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor_id,
        action="workflow_executed",
        entity_type="workflow_execution",
        entity_id=wf_exec.id,
        metadata={"trigger_event": wf_exec.trigger_event, "status": final_st.value},
        access_token=access_token,
    )
    return updated or wf_exec


def trigger_workflow(
    actor: CurrentUserResponse,
    payload: WorkflowTriggerRequest,
    repo: DataRepository,
    access_token: str | None = None,
    background_tasks: BackgroundTasks | None = None,
    run_async: bool = False,
) -> WorkflowExecutionResponse:
    """Create and execute (sync or queued in FastAPI BackgroundTasks) an event workflow."""
    if payload.idempotency_key:
        existing = repo.get_workflow_execution_by_idempotency(
            payload.idempotency_key, access_token
        )
        if existing is not None:
            return existing

    bp = WORKFLOW_BLUEPRINTS[payload.trigger_event.value]
    defs = repo.list_workflow_definitions(access_token)
    matched_def = next(
        (d for d in defs if d.trigger_event == payload.trigger_event.value), None
    )
    if matched_def and not matched_def.enabled:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Workflow '{matched_def.name}' is currently disabled.",
            error_code="WORKFLOW_DISABLED",
        )

    wf_exec = repo.create_workflow_execution(
        workflow_id=matched_def.id if matched_def else None,
        workflow_key=matched_def.workflow_key if matched_def else bp["workflow_key"],
        trigger_event=payload.trigger_event.value,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        actor_id=actor.id,
        idempotency_key=payload.idempotency_key,
        max_retries=matched_def.max_retries if matched_def else 2,
        context=payload.context,
        access_token=access_token,
    )

    if run_async and background_tasks is not None:
        background_tasks.add_task(
            _execute_workflow_steps,
            wf_exec,
            actor.id,
            payload.simulate_failure,
            repo,
            access_token,
        )
        return wf_exec

    return _execute_workflow_steps(
        wf_exec=wf_exec,
        actor_id=actor.id,
        simulate_failure=payload.simulate_failure,
        repo=repo,
        access_token=access_token,
    )


def dispatch_domain_event(
    actor: CurrentUserResponse,
    trigger_event: WorkflowTriggerEvent,
    entity_type: str,
    entity_id: str,
    repo: DataRepository,
    context: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    access_token: str | None = None,
) -> WorkflowExecutionResponse | None:
    """Safely record an event-driven workflow when a primary portal action succeeds."""
    try:
        return trigger_workflow(
            actor=actor,
            payload=WorkflowTriggerRequest(
                trigger_event=trigger_event,
                entity_type=entity_type,
                entity_id=entity_id,
                context=context or {},
                idempotency_key=idempotency_key or f"{trigger_event.value}:{entity_id}",
            ),
            repo=repo,
            access_token=access_token,
        )
    except Exception:
        return None


def retry_workflow_execution(
    actor: CurrentUserResponse,
    execution_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> WorkflowExecutionResponse:
    """Retry a failed workflow execution (admin only)."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can retry failed workflows.")
    wf = repo.get_workflow_execution_by_id(execution_id, access_token)
    if wf is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow execution not found.",
            error_code="WORKFLOW_NOT_FOUND",
        )
    if wf.status != WorkflowStatus.FAILED:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only failed workflows can be retried (current: {wf.status.value}).",
            error_code="WORKFLOW_NOT_FAILED",
        )
    if wf.retry_count >= wf.max_retries:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Maximum retry limit ({wf.max_retries}) reached.",
            error_code="RETRY_LIMIT_EXCEEDED",
        )
    restarted = repo.update_workflow_execution(
        wf.id,
        WorkflowStatus.RUNNING,
        retry_count=wf.retry_count + 1,
        error_message=None,
        finished=False,
        access_token=access_token,
    )
    assert restarted is not None
    return _execute_workflow_steps(
        wf_exec=restarted,
        actor_id=actor.id,
        simulate_failure=False,
        repo=repo,
        access_token=access_token,
    )


def cancel_workflow_execution(
    actor: CurrentUserResponse,
    execution_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> WorkflowExecutionResponse:
    """Cancel a queued, running, or waiting workflow."""
    wf = repo.get_workflow_execution_by_id(execution_id, access_token)
    if wf is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow execution not found.",
            error_code="WORKFLOW_NOT_FOUND",
        )
    if actor.role != UserRole.ADMIN and wf.actor_id != actor.id:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only cancel your own workflow executions.",
            error_code="WORKFLOW_ACCESS_DENIED",
        )
    if wf.status in {WorkflowStatus.COMPLETED, WorkflowStatus.CANCELLED}:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel workflow already in '{wf.status.value}' state.",
            error_code="WORKFLOW_TERMINAL",
        )
    cancelled = repo.update_workflow_execution(
        wf.id,
        WorkflowStatus.CANCELLED,
        error_message="Cancelled by user.",
        finished=True,
        access_token=access_token,
    )
    assert cancelled is not None
    return cancelled


def list_approvals(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[ApprovalRequestResponse]:
    """List approval requests scoped by role (all for admin, own target_user_id for resident)."""
    if actor.role == UserRole.ADMIN:
        return repo.list_approval_requests(limit=80, access_token=access_token)
    if actor.role == UserRole.RESIDENT:
        return repo.list_approval_requests(target_user_id=actor.id, limit=50, access_token=access_token)
    return []


def decide_approval(
    actor: CurrentUserResponse,
    approval_id: str,
    payload: ApprovalDecisionPayload,
    repo: DataRepository,
    access_token: str | None = None,
) -> ApprovalRequestResponse:
    """Explicit human-in-the-loop approval or rejection of a workflow checkpoint."""
    if payload.decision not in {ApprovalStatus.APPROVED, ApprovalStatus.REJECTED}:
        raise ApiError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Decision must be 'approved' or 'rejected'.",
            error_code="INVALID_DECISION",
        )

    ap = repo.get_approval_request_by_id(approval_id, access_token)
    if ap is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
            error_code="APPROVAL_NOT_FOUND",
        )
    if ap.status != ApprovalStatus.PENDING:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request is already '{ap.status.value}'.",
            error_code="APPROVAL_ALREADY_DECIDED",
        )

    if ap.request_type == ApprovalRequestType.VISITOR_HOST_APPROVAL:
        if actor.role != UserRole.RESIDENT or (ap.target_user_id and ap.target_user_id != actor.id):
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the concerned host resident can approve or reject visitor entry.",
                error_code="FORBIDDEN_ROLE",
            )
    else:
        require_roles(
            actor,
            {UserRole.ADMIN},
            "Only administrators can approve or reject financial/workflow checkpoints.",
        )

    decided = repo.decide_approval_request(
        approval_id=ap.id,
        decision=payload.decision,
        decided_by=actor.id,
        note=payload.note,
        access_token=access_token,
    )
    assert decided is not None

    # Apply downstream approved business action safely
    if (
        payload.decision == ApprovalStatus.APPROVED
        and ap.request_type == ApprovalRequestType.SUPPLIER_BULK_PURCHASE
        and ap.entity_type == "group_campaign"
    ):
        repo.approve_group_campaign(ap.entity_id, actor.id, access_token)

    if ap.workflow_execution_id:
        wf_status = (
            WorkflowStatus.COMPLETED
            if payload.decision == ApprovalStatus.APPROVED
            else WorkflowStatus.CANCELLED
        )
        repo.update_workflow_execution(
            ap.workflow_execution_id,
            wf_status,
            finished=True,
            access_token=access_token,
        )

    if ap.requested_by:
        send_safe_notification(
            repo=repo,
            recipient_id=ap.requested_by,
            event_type="approval_decision",
            title=f"{ap.title}: {payload.decision.value.title()}",
            body=payload.note or f"Request has been {payload.decision.value}.",
            category="workflow",
            deep_link="ai_control",
            dedupe_key=f"ap:{ap.id}:{payload.decision.value}",
            access_token=access_token,
        )

    repo.record_audit_log(
        actor_id=actor.id,
        action=f"approval_{payload.decision.value}",
        entity_type="approval_request",
        entity_id=ap.id,
        metadata={"request_type": ap.request_type.value, "entity_id": ap.entity_id},
        access_token=access_token,
    )
    return decided


def list_agents(
    repo: DataRepository, access_token: str | None = None
) -> list[AIAgentResponse]:
    return repo.list_ai_agents(access_token)


def toggle_agent(
    actor: CurrentUserResponse,
    agent_key: str,
    enabled: bool,
    repo: DataRepository,
    access_token: str | None = None,
) -> AIAgentResponse:
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can enable or disable AI agents.")
    updated = repo.set_ai_agent_enabled(agent_key, enabled, access_token)
    if updated is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"AI Agent '{agent_key}' not found.",
            error_code="AGENT_NOT_FOUND",
        )
    repo.record_audit_log(
        actor_id=actor.id,
        action="ai_agent_toggled",
        entity_type="ai_agent",
        entity_id=agent_key,
        metadata={"enabled": enabled},
        access_token=access_token,
    )
    return updated


def get_control_center_dashboard(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> AIControlCenterDashboardResponse:
    """Return full AI Agent Control Center metrics, workflows, approvals, and scrubbed logs."""
    require_roles(actor, {UserRole.ADMIN}, "Only administrators can access the AI Agent Control Center.")
    agents = repo.list_ai_agents(access_token)
    defs = repo.list_workflow_definitions(access_token)
    wfs = repo.list_workflow_executions(actor_id=None, limit=60, access_token=access_token)
    approvals = repo.list_approval_requests(limit=60, access_token=access_token)
    agent_execs = repo.list_agent_executions(actor_id=None, limit=60, access_token=access_token)
    tool_logs = repo.list_agent_logs(actor_id=None, execution_id=None, limit=80, access_token=access_token)

    return AIControlCenterDashboardResponse(
        total_agents=len(agents),
        active_agents=sum(1 for a in agents if a.enabled),
        workflows_executed=len(wfs),
        successful_executions=sum(1 for w in wfs if w.status == WorkflowStatus.COMPLETED),
        failed_executions=sum(1 for w in wfs if w.status == WorkflowStatus.FAILED),
        pending_approvals=sum(1 for ap in approvals if ap.status == ApprovalStatus.PENDING),
        agents=agents,
        workflow_definitions=defs,
        workflow_executions=wfs,
        approvals=approvals,
        agent_executions=agent_execs,
        tool_logs=tool_logs,
    )
