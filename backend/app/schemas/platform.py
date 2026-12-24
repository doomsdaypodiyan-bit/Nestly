"""Notifications, audit logs, and agent orchestrator schemas."""

from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class NotificationPriority(str, Enum):
    """Priority severity for centralized notifications."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class NotificationResponse(BaseModel):
    """Persisted in-app, realtime, email, or push notification."""

    id: str
    recipient_id: str
    channel: str
    event_type: str
    category: str = "general"
    priority: str = "normal"
    deep_link: str | None = None
    dedupe_key: str | None = None
    title: str
    body: str
    delivery_status: str
    safe_error_details: str | None = None
    sent_at: datetime
    read_at: datetime | None = None


class NotificationListResponse(BaseModel):
    """List of notifications with unread count."""

    items: list[NotificationResponse]
    unread_count: int


class NotificationPreferenceResponse(BaseModel):
    """Per-user notification delivery channel preferences."""

    user_id: str
    in_app_enabled: bool = True
    realtime_enabled: bool = True
    email_enabled: bool = False
    push_enabled: bool = False
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    updated_at: datetime | None = None


class NotificationPreferenceUpdate(BaseModel):
    """Patch payload for notification preferences."""

    model_config = ConfigDict(extra="forbid")

    in_app_enabled: bool | None = None
    realtime_enabled: bool | None = None
    email_enabled: bool | None = None
    push_enabled: bool | None = None
    quiet_hours_start: str | None = Field(default=None, max_length=10)
    quiet_hours_end: str | None = Field(default=None, max_length=10)


class AuditLogResponse(BaseModel):
    """Audit trail entry with sensitive fields excluded."""

    id: str
    actor_id: str
    action: str
    entity_type: str
    entity_id: str
    timestamp: datetime
    metadata: dict[str, Any] = {}


class AgentExecutionStatus(str, Enum):
    """Terminal or waiting status of an agent workflow execution."""

    RUNNING = "running"
    COMPLETED = "completed"
    PENDING_APPROVAL = "pending_approval"
    FAILED = "failed"
    BLOCKED = "blocked"


class AgentToolTrace(BaseModel):
    """Single logged tool invocation within an execution."""

    step: int
    agent: str
    tool: str
    status: str
    input_summary: dict[str, Any] = {}
    safe_result_summary: dict[str, Any] = {}
    error_code: str | None = None
    timestamp: datetime


class AgentExecuteRequest(BaseModel):
    """Natural-language request routed through the Community Orchestrator."""

    model_config = ConfigDict(extra="forbid")

    request: str = Field(..., min_length=3, max_length=1500)
    idempotency_key: str | None = Field(default=None, max_length=128)


class AgentExecuteResponse(BaseModel):
    """Verified outcome returned by the Community Orchestrator."""

    execution_id: str
    actor_id: str
    actor_role: str
    domain: str
    specialist_agent: str
    intent: str
    llm_mode: str
    approval_state: str
    final_status: AgentExecutionStatus
    final_response: str
    tool_traces: list[AgentToolTrace] = []
    started_at: datetime
    finished_at: datetime


class AgentExecutionSummary(BaseModel):
    """Stored agent execution log record."""

    id: str
    execution_id: str
    actor_id: str
    agent: str
    tool: str
    status: str
    input_summary: dict[str, Any] = {}
    safe_result_summary: dict[str, Any] = {}
    error_code: str | None = None
    started_at: datetime
    finished_at: datetime | None = None


class AgentMetricsResponse(BaseModel):
    """Evaluation metrics derived from persisted agent execution logs."""

    total_executions: int
    completed_count: int
    pending_approval_count: int
    blocked_count: int
    failed_count: int
    workflow_completion_rate: float
    tool_execution_success_rate: float
    approval_enforcement_blocks: int
    median_latency_ms: float


class AIAgentResponse(BaseModel):
    """Registered specialist AI agent entry in AI Control Center."""

    id: str
    agent_key: str
    display_name: str
    domain: str
    description: str = ""
    responsibilities: list[str] = []
    enabled: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AIAgentToggleRequest(BaseModel):
    """Admin payload to enable or disable an AI specialist agent."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool


class AgentExecutionRecordResponse(BaseModel):
    """High-level AI agent execution summary persisted in agent_executions."""

    id: str
    execution_id: str
    actor_id: str
    actor_role: str
    domain: str
    specialist_agent: str
    intent: str
    trigger_event: str | None = None
    llm_mode: str = "deterministic_fallback"
    approval_state: str = "not_required"
    status: str
    summary: str = ""
    duration_ms: int = 0
    started_at: datetime
    finished_at: datetime | None = None


class WorkflowTriggerEvent(str, Enum):
    """Supported event-driven workflow triggers."""

    VISITOR_REGISTERED = "visitor_registered"
    VISITOR_APPROVED = "visitor_approved"
    BOOKING_CREATED = "booking_created"
    BOOKING_CANCELLED = "booking_cancelled"
    GROCERY_ORDER_PLACED = "grocery_order_placed"
    GROUP_PURCHASE_TARGET_REACHED = "group_purchase_target_reached"
    COMPLAINT_SUBMITTED = "complaint_submitted"
    TICKET_ASSIGNED = "ticket_assigned"
    TICKET_COMPLETED = "ticket_completed"
    EMERGENCY_INCIDENT_REPORTED = "emergency_incident_reported"


class WorkflowStatus(str, Enum):
    """Workflow execution lifecycle state."""

    QUEUED = "queued"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowDefinitionResponse(BaseModel):
    """Event-driven workflow blueprint."""

    id: str
    workflow_key: str
    name: str
    description: str = ""
    trigger_event: str
    agent_key: str
    enabled: bool = True
    steps_config: list[str] = []
    max_retries: int = 2
    created_at: datetime | None = None


class WorkflowExecutionStepResponse(BaseModel):
    """Single step in a workflow execution."""

    id: str
    workflow_execution_id: str
    step_order: int
    step_name: str
    action_type: str
    agent_key: str | None = None
    tool_name: str | None = None
    status: str
    input_summary: dict[str, Any] = {}
    output_summary: dict[str, Any] = {}
    error_message: str | None = None
    duration_ms: int = 0
    started_at: datetime
    finished_at: datetime | None = None


class WorkflowExecutionResponse(BaseModel):
    """Tracked event-driven workflow execution with step breakdown."""

    id: str
    workflow_id: str | None = None
    workflow_key: str
    trigger_event: str
    entity_type: str
    entity_id: str
    actor_id: str
    idempotency_key: str | None = None
    status: WorkflowStatus
    retry_count: int = 0
    max_retries: int = 2
    error_message: str | None = None
    context: dict[str, Any] = {}
    started_at: datetime
    finished_at: datetime | None = None
    created_at: datetime
    steps: list[WorkflowExecutionStepResponse] = []


class WorkflowTriggerRequest(BaseModel):
    """API payload to trigger an event-driven workflow."""

    model_config = ConfigDict(extra="forbid")

    trigger_event: WorkflowTriggerEvent
    entity_type: str = Field(..., min_length=2, max_length=60)
    entity_id: str = Field(..., min_length=1, max_length=120)
    context: dict[str, Any] = {}
    idempotency_key: str | None = Field(default=None, max_length=128)
    simulate_failure: bool = False


class ApprovalRequestType(str, Enum):
    """Categories of human-in-the-loop approval checkpoints."""

    SUPPLIER_BULK_PURCHASE = "supplier_bulk_purchase"
    EMERGENCY_ESCALATION = "emergency_escalation"
    WORKFLOW_ACTION = "workflow_action"
    VISITOR_HOST_APPROVAL = "visitor_host_approval"


class ApprovalStatus(str, Enum):
    """Status of a human approval request."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class ApprovalRequestResponse(BaseModel):
    """Human approval checkpoint record."""

    id: str
    workflow_execution_id: str | None = None
    request_type: ApprovalRequestType
    entity_type: str
    entity_id: str
    title: str
    description: str = ""
    requested_by: str | None = None
    assigned_role: str = "admin"
    target_user_id: str | None = None
    status: ApprovalStatus
    decision_note: str | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None
    metadata: dict[str, Any] = {}
    created_at: datetime


class ApprovalDecisionPayload(BaseModel):
    """Approve or reject payload for an approval checkpoint."""

    model_config = ConfigDict(extra="forbid")

    decision: ApprovalStatus
    note: str | None = Field(default=None, max_length=400)


class AIControlCenterDashboardResponse(BaseModel):
    """Unified payload for Admin AI Agent Control Center."""

    total_agents: int
    active_agents: int
    workflows_executed: int
    successful_executions: int
    failed_executions: int
    pending_approvals: int
    agents: list[AIAgentResponse] = []
    workflow_definitions: list[WorkflowDefinitionResponse] = []
    workflow_executions: list[WorkflowExecutionResponse] = []
    approvals: list[ApprovalRequestResponse] = []
    agent_executions: list[AgentExecutionRecordResponse] = []
    tool_logs: list[AgentExecutionSummary] = []
