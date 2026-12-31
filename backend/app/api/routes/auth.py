"""Authenticated identity, profile, and admin user management routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, status

from app.api.deps import get_active_user, get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import (
    AdminApartmentAssignRequest,
    AdminUserDirectoryResponse,
    AdminUserRoleUpdate,
    AdminUserStatusUpdate,
    ApartmentRecord,
    CurrentUserResponse,
    ProfileUpdate,
    ResidentApartmentLinkRequest,
    StaffInviteCreate,
    StaffInviteResponse,
)
from app.schemas.common import ErrorResponse
from app.services import auth_service

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Get current authenticated user, server-validated role, and account status",
)
def read_me(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
) -> CurrentUserResponse:
    """Return the authenticated user's profile, role, status, and active apartments."""
    return current_user


@router.get(
    "/profile",
    response_model=CurrentUserResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Alias for current authenticated user profile",
)
def read_profile(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
) -> CurrentUserResponse:
    """Return the authenticated user's profile, role, status, and active apartments."""
    return current_user


@router.patch(
    "/profile",
    response_model=CurrentUserResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Update allowed profile fields (display_name, phone, avatar_url, skills)",
)
def update_profile(
    payload: ProfileUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CurrentUserResponse:
    """Update profile fields without ever allowing role or status self-changes."""
    return auth_service.update_own_profile(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/apartments",
    response_model=list[ApartmentRecord],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List apartments permitted for the authenticated active user",
)
def list_apartments(
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[ApartmentRecord]:
    """Return all apartments for admin/security, or own apartments for residents."""
    return auth_service.list_permitted_apartments(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/apartments/available",
    response_model=list[ApartmentRecord],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List unassigned apartment units available for resident onboarding",
)
def list_available_apartments(
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[ApartmentRecord]:
    """Return apartments with no active resident assigned."""
    return auth_service.list_available_apartments(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/apartments/link",
    response_model=CurrentUserResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Link an unassigned apartment unit to the signed-in resident",
)
def link_own_apartment(
    payload: ResidentApartmentLinkRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CurrentUserResponse:
    """Allow an unlinked resident to link an unassigned apartment unit."""
    return auth_service.link_own_apartment(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/residents",
    response_model=list[CurrentUserResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List resident profiles and linked apartments (admin only)",
)
def list_residents(
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[CurrentUserResponse]:
    """Allow admins to inspect residents and their linked apartments."""
    return auth_service.list_residents(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/apartments/assign",
    response_model=CurrentUserResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Assign an apartment unit to a resident (admin only)",
)
def assign_resident_apartment(
    payload: AdminApartmentAssignRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CurrentUserResponse:
    """Allow community admins to assign a unit to any resident."""
    return auth_service.admin_assign_apartment(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/admin/users",
    response_model=AdminUserDirectoryResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List all user accounts and staff invitations (admin only)",
)
def list_admin_users(
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> AdminUserDirectoryResponse:
    """Return all community users and staff invitations for Admin User Management."""
    return auth_service.list_admin_user_directory(
        actor=current_user,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/admin/users/invite",
    response_model=StaffInviteResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Invite Security or Maintenance staff member (admin only)",
)
def invite_staff(
    payload: StaffInviteCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> StaffInviteResponse:
    """Create a staff invitation and dispatch Supabase invite email when enabled."""
    return auth_service.invite_staff_member(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.delete(
    "/admin/users/invitations/{invitation_id}",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Revoke a pending staff invitation (admin only)",
)
def revoke_invitation(
    invitation_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> dict[str, str]:
    """Revoke a pending staff invitation."""
    return auth_service.revoke_staff_invitation(
        actor=current_user,
        invitation_id=str(invitation_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.patch(
    "/admin/users/{user_id}/status",
    response_model=CurrentUserResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Approve, reject, suspend, or deactivate a user account (admin only)",
)
def update_admin_user_status(
    user_id: UUID,
    payload: AdminUserStatusUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CurrentUserResponse:
    """Update a user's lifecycle status with staff activation verification."""
    return auth_service.update_user_status(
        actor=current_user,
        target_user_id=str(user_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.patch(
    "/admin/users/{user_id}/role",
    response_model=CurrentUserResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Assign or update a user's community role (admin only)",
)
def update_admin_user_role(
    user_id: UUID,
    payload: AdminUserRoleUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_active_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CurrentUserResponse:
    """Assign a role (resident, admin, security, maintenance) to a user."""
    return auth_service.update_user_role(
        actor=current_user,
        target_user_id=str(user_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )
