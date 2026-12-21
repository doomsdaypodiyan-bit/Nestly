"""Notifications, audit logs, and agent orchestrator schemas."""

from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    """Persisted in-app or simulated email-sink notification."""

    id: str
    recipient_id: str
    channel: str
    event_type: str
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
