"""Admin AI Agent Control Center, workflow automation, and approval checkpoint routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.common import ErrorResponse
from app.schemas.platform import (
    AIControlCenterDashboardResponse,
    AIAgentResponse,
    AIAgentToggleRequest,
    ApprovalDecisionPayload,
    ApprovalRequestResponse,
    WorkflowExecutionResponse,
    WorkflowTriggerRequest,
)
from app.services import workflow_service

router = APIRouter(prefix="/api", tags=["AI Control Center & Workflows"])


@router.get(
    "/ai-control/dashboard",
    response_model=AIControlCenterDashboardResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Get Admin AI Agent Control Center dashboard (admin only)",
)
def get_ai_control_dashboard(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> AIControlCenterDashboardResponse:
    return workflow_service.get_control_center_dashboard(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.get(
    "/ai-control/agents",
    response_model=list[AIAgentResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List specialist AI agents and enabled status",
)
def list_ai_agents(
    _current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[AIAgentResponse]:
    return workflow_service.list_agents(repo=repo, access_token=identity.access_token)


@router.patch(
    "/ai-control/agents/{agent_key}",
    response_model=AIAgentResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Enable or disable an AI specialist agent (admin only)",
)
def toggle_ai_agent(
    agent_key: str,
    payload: AIAgentToggleRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> AIAgentResponse:
    return workflow_service.toggle_agent(
        actor=current_user,
        agent_key=agent_key,
        enabled=payload.enabled,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/workflows/trigger",
    response_model=WorkflowExecutionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Trigger an event-driven workflow (sync or FastAPI BackgroundTasks)",
)
def trigger_workflow(
    payload: WorkflowTriggerRequest,
    background_tasks: BackgroundTasks,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    run_async: bool = Query(default=False),
) -> WorkflowExecutionResponse:
    return workflow_service.trigger_workflow(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
        background_tasks=background_tasks,
        run_async=run_async,
    )


@router.get(
    "/workflows/executions",
    response_model=list[WorkflowExecutionResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List workflow executions scoped to role",
)
def list_workflow_executions(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[WorkflowExecutionResponse]:
    scoped_actor = None if current_user.role == UserRole.ADMIN else current_user.id
    return repo.list_workflow_executions(
        actor_id=scoped_actor, limit=60, access_token=identity.access_token
    )


@router.post(
    "/workflows/executions/{execution_id}/retry",
    response_model=WorkflowExecutionResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Retry a failed workflow execution (admin only)",
)
def retry_workflow(
    execution_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> WorkflowExecutionResponse:
    return workflow_service.retry_workflow_execution(
        actor=current_user,
        execution_id=str(execution_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/workflows/executions/{execution_id}/cancel",
    response_model=WorkflowExecutionResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Cancel a running or waiting workflow execution",
)
def cancel_workflow(
    execution_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> WorkflowExecutionResponse:
    return workflow_service.cancel_workflow_execution(
        actor=current_user,
        execution_id=str(execution_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/approvals",
    response_model=list[ApprovalRequestResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List pending and historical human approval checkpoints",
)
def list_approvals(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[ApprovalRequestResponse]:
    return workflow_service.list_approvals(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.post(
    "/approvals/{approval_id}/decide",
    response_model=ApprovalRequestResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Approve or reject a workflow approval checkpoint",
)
def decide_approval(
    approval_id: UUID,
    payload: ApprovalDecisionPayload,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ApprovalRequestResponse:
    return workflow_service.decide_approval(
        actor=current_user,
        approval_id=str(approval_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )
