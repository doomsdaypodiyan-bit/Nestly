"""Security dashboard, delivery tracking, alerts, and daily visitor report routes."""

from datetime import date
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.security_ops import (
    DailyVisitorReportResponse,
    DeliveryCreate,
    DeliveryResponse,
    DeliveryStatusUpdate,
    SecurityAlertCreate,
    SecurityAlertResponse,
    SecurityAlertStatusUpdate,
    SecurityDashboardSummary,
)
from app.services import security_service

router = APIRouter(prefix="/api/security", tags=["Security Operations"])


@router.get(
    "/dashboard",
    response_model=SecurityDashboardSummary,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Get live security gate dashboard metrics and recent activities",
)
def read_security_dashboard(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> SecurityDashboardSummary:
    """Return real-time gate KPIs for security personnel and admins."""
    return security_service.get_security_dashboard(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.get(
    "/deliveries",
    response_model=list[DeliveryResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List gate deliveries (unit-scoped for residents, all for security/admin)",
)
def list_deliveries(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[DeliveryResponse]:
    """Return incoming and historical deliveries permitted for the actor."""
    return security_service.list_deliveries(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.post(
    "/deliveries",
    response_model=DeliveryResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Record a food/grocery/courier/medicine delivery and notify residents",
)
def create_delivery(
    payload: DeliveryCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> DeliveryResponse:
    """Log an incoming delivery at the gate and alert the unit's residents."""
    return security_service.register_delivery(
        actor=current_user, payload=payload, repo=repo, access_token=identity.access_token
    )


@router.patch(
    "/deliveries/{delivery_id}/status",
    response_model=DeliveryResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Update delivery collection status",
)
def update_delivery_status(
    delivery_id: UUID,
    payload: DeliveryStatusUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> DeliveryResponse:
    """Update delivery status (collected/returned)."""
    return security_service.update_delivery_status(
        actor=current_user,
        delivery_id=str(delivery_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/alerts",
    response_model=list[SecurityAlertResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List security alerts and incident history (security and admin only)",
)
def list_security_alerts(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[SecurityAlertResponse]:
    """Return suspicious activity and emergency alert history."""
    return security_service.list_security_alerts(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.post(
    "/alerts",
    response_model=SecurityAlertResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Report suspicious activity or emergency alert and notify admins",
)
def create_security_alert(
    payload: SecurityAlertCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> SecurityAlertResponse:
    """Persist an incident alert and notify authorized community administrators."""
    return security_service.create_security_alert(
        actor=current_user, payload=payload, repo=repo, access_token=identity.access_token
    )


@router.patch(
    "/alerts/{alert_id}/status",
    response_model=SecurityAlertResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Acknowledge or resolve a security alert",
)
def update_security_alert_status(
    alert_id: UUID,
    payload: SecurityAlertStatusUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> SecurityAlertResponse:
    """Update incident status to acknowledged or resolved."""
    return security_service.update_security_alert_status(
        actor=current_user,
        alert_id=str(alert_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/reports/daily",
    response_model=DailyVisitorReportResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Generate daily visitor activity report (security and admin only)",
)
def get_daily_visitor_report(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    target_date: date = Query(default_factory=date.today, alias="date"),
) -> DailyVisitorReportResponse:
    """Return authorized daily summary and visitor rows for a given UTC date."""
    return security_service.generate_daily_visitor_report(
        actor=current_user,
        target_date=target_date,
        repo=repo,
        access_token=identity.access_token,
    )
