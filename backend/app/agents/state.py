"""Shared agent state and structured tool result models."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel

from app.schemas.platform import AgentExecutionStatus, AgentToolTrace


class ToolResult(BaseModel):
    """Structured result returned by every allowlisted tool."""

    success: bool
    data: dict[str, Any] | list[Any] | None = None
    error_code: str | None = None
    message: str
    retryable: bool = False
    requires_human_approval: bool = False


@dataclass
class AgentState:
    """Mutable workflow state shared across Orchestrator and specialist agents."""

    execution_id: str
    actor_id: str
    actor_role: str
    user_request: str
    domain: str = "general"
    specialist_agent: str = "orchestrator"
    intent: str = "unknown"
    llm_mode: str = "deterministic_fallback"
    plan: list[dict[str, Any]] = field(default_factory=list)
    traces: list[AgentToolTrace] = field(default_factory=list)
    results: list[ToolResult] = field(default_factory=list)
    approval_state: str = "not_required"
    final_status: AgentExecutionStatus = AgentExecutionStatus.RUNNING
    final_response: str = ""
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None
