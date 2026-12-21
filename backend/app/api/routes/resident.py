"""Resident dashboard, family members, activity history, and community information routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.resident import (
    CommunityContactCreate,
    CommunityContactResponse,
    CommunityEventCreate,
    CommunityEventResponse,
    CommunityInfoResponse,
    CommunityNoticeCreate,
    CommunityNoticeResponse,
    FamilyMemberCreate,
    FamilyMemberResponse,
    ResidentActivityItem,
    ResidentDashboardSummary,
)
from app.services import resident_service

router = APIRouter(prefix="/api", tags=["Resident Portal & Community"])


@router.get(
    "/resident/dashboard",
    response_model=ResidentDashboardSummary,
    responses={401: {"model": ErrorResponse}},
    summary="Fetch live resident dashboard metrics, breakdowns, and announcements",
)
def read_resident_dashboard(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ResidentDashboardSummary:
    """Return dynamic resident dashboard KPIs computed strictly from Postgres."""
    return resident_service.get_resident_dashboard(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.get(
    "/resident/family-members",
    response_model=list[FamilyMemberResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List household family members for the signed-in resident",
)
def list_family_members(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[FamilyMemberResponse]:
    """Return only the authenticated user's registered family members."""
    return resident_service.list_family_members(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.post(
    "/resident/family-members",
    response_model=FamilyMemberResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Add a household family member",
)
def create_family_member(
    payload: FamilyMemberCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> FamilyMemberResponse:
    """Persist a family member scoped to the signed-in resident."""
    return resident_service.add_family_member(
        actor=current_user, payload=payload, repo=repo, access_token=identity.access_token
    )


@router.delete(
    "/resident/family-members/{member_id}",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Remove a household family member",
)
def delete_family_member(
    member_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> dict[str, str]:
    """Remove a family member owned by the signed-in resident."""
    return resident_service.remove_family_member(
        actor=current_user,
        member_id=str(member_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/resident/activity",
    response_model=list[ResidentActivityItem],
    responses={401: {"model": ErrorResponse}},
    summary="Get unified resident service, booking, grocery, and visitor activity",
)
def list_resident_activity(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[ResidentActivityItem]:
    """Return chronological activity feed derived from the resident's DB records."""
    return resident_service.get_resident_activity(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.get(
    "/community/info",
    response_model=CommunityInfoResponse,
    responses={401: {"model": ErrorResponse}},
    summary="Get community notices, upcoming events, and important contacts",
)
def read_community_info(
    _current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CommunityInfoResponse:
    """Return dynamic community announcements, events, and directory contacts."""
    return resident_service.get_community_info(
        repo=repo, access_token=identity.access_token
    )


@router.post(
    "/community/notices",
    response_model=CommunityNoticeResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Publish a community announcement (admin only)",
)
def publish_community_notice(
    payload: CommunityNoticeCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CommunityNoticeResponse:
    """Allow community admins to post a notice."""
    return resident_service.create_notice(
        actor=current_user, payload=payload, repo=repo, access_token=identity.access_token
    )


@router.post(
    "/community/events",
    response_model=CommunityEventResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Publish a community event (admin only)",
)
def publish_community_event(
    payload: CommunityEventCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CommunityEventResponse:
    """Allow community admins to add an upcoming event."""
    return resident_service.create_event(
        actor=current_user, payload=payload, repo=repo, access_token=identity.access_token
    )


@router.post(
    "/community/contacts",
    response_model=CommunityContactResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Add an important community contact (admin only)",
)
def create_community_contact(
    payload: CommunityContactCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CommunityContactResponse:
    """Allow community admins to add a directory or emergency contact."""
    return resident_service.create_contact(
        actor=current_user, payload=payload, repo=repo, access_token=identity.access_token
    )
