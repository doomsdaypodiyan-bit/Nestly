"""Community Orchestrator agent execution, trace retrieval, and evaluation metrics routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends

from app.agents.orchestrator import (
    CommunityOrchestrator,
    compute_agent_metrics,
    get_execution_traces,
)
from app.api.deps import get_current_user, get_identity, get_repository
from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.platform import (
    AgentExecuteRequest,
    AgentExecuteResponse,
    AgentExecutionSummary,
    AgentMetricsResponse,
)

router = APIRouter(prefix="/api/agent", tags=["Agent Orchestrator"])


@router.post(
    "/execute",
    response_model=AgentExecuteResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Execute a natural-language request via Nestly's Community Orchestrator",
)
def execute_agent_workflow(
    payload: AgentExecuteRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> AgentExecuteResponse:
    """Route intent to specialist tools while enforcing role & human-approval boundaries."""
    orchestrator = CommunityOrchestrator()
    return orchestrator.execute(
        actor=current_user,
        payload=payload,
        settings=settings,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/executions",
    response_model=list[AgentExecutionSummary],
    responses={401: {"model": ErrorResponse}},
    summary="List recent agent execution logs permitted for the signed-in user",
)
def list_agent_executions(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[AgentExecutionSummary]:
    """Return recent agent execution logs (own for residents/staff, all for admin)."""
    return get_execution_traces(
        actor=current_user,
        execution_id=None,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/executions/{execution_id}",
    response_model=list[AgentExecutionSummary],
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
    },
    summary="Get trace steps for a specific agent execution",
)
def get_agent_execution(
    execution_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[AgentExecutionSummary]:
    """Fetch execution traces for one workflow run (rejecting cross-user access)."""
    return get_execution_traces(
        actor=current_user,
        execution_id=str(execution_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/metrics",
    response_model=AgentMetricsResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Compute evaluation metrics from persisted agent execution logs (admin only)",
)
def get_agent_metrics(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> AgentMetricsResponse:
    """Return workflow completion, tool success, approval blocks, and median latency."""
    return compute_agent_metrics(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )
