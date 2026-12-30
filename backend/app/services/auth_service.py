"""Authentication and profile resolution service."""

from fastapi import status

from app.core.security import ApiError, AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import (
    AdminApartmentAssignRequest,
    ApartmentRecord,
    CurrentUserResponse,
    ProfileUpdate,
    ResidentApartmentLinkRequest,
    UserRole,
)
from app.services.common import require_roles


def resolve_current_user(
    identity: AuthenticatedIdentity,
    repo: DataRepository,
) -> CurrentUserResponse:
    """Load or safely provision the authoritative server-side user profile and apartments."""
    profile = repo.get_user_profile(
        user_id=identity.user_id,
        email=identity.email,
        access_token=identity.access_token,
    )
    if profile is None:
        profile = repo.ensure_resident_profile(
            user_id=identity.user_id,
            email=identity.email,
            display_name=identity.display_name,
            avatar_url=identity.avatar_url,
            access_token=identity.access_token,
        )
    if profile is None:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated user does not have a provisioned Nestly profile.",
            error_code="PROFILE_NOT_FOUND",
        )
    return profile


def update_own_profile(
    actor: CurrentUserResponse,
    payload: ProfileUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Update allowed profile fields (display_name, phone) for the signed-in user."""
    updated = repo.update_user_profile(
        user_id=actor.id,
        email=actor.email,
        display_name=payload.display_name,
        phone=payload.phone,
        avatar_url=payload.avatar_url,
        access_token=access_token,
    )
    if updated is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
            error_code="PROFILE_NOT_FOUND",
        )
    return updated


def list_permitted_apartments(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[ApartmentRecord]:
    """Return all apartments for admin/security or active memberships for residents."""
    if actor.role in (UserRole.ADMIN, UserRole.SECURITY):
        return repo.list_apartments(resident_id=None, access_token=access_token)
    if actor.role == UserRole.RESIDENT:
        return repo.list_apartments(resident_id=actor.id, access_token=access_token)
    return []


def list_available_apartments(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[ApartmentRecord]:
    """Return unassigned apartment units available for onboarding."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Only residents and admins can view available apartments.",
    )
    return repo.list_available_apartments(access_token=access_token)


def link_own_apartment(
    actor: CurrentUserResponse,
    payload: ResidentApartmentLinkRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Allow an unlinked resident to claim an unassigned apartment unit."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only resident accounts can link a residential unit.",
    )
    if actor.apartments:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your account already has an active apartment linked. Contact an admin to modify unit assignments.",
            error_code="APARTMENT_ALREADY_LINKED",
        )
    return repo.link_resident_apartment(
        user_id=actor.id,
        email=actor.email,
        apartment_id=payload.apartment_id,
        relationship=payload.relationship.value,
        require_unassigned=True,
        access_token=access_token,
    )


def list_residents(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[CurrentUserResponse]:
    """List resident profiles and their linked units (admin only)."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only community admins can list resident accounts.",
    )
    return repo.list_residents(access_token=access_token)


def admin_assign_apartment(
    actor: CurrentUserResponse,
    payload: AdminApartmentAssignRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Allow a community admin to assign any apartment unit to a resident."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only community admins can assign apartments to other users.",
    )
    target = repo.get_user_profile(
        user_id=payload.resident_id,
        email=None,
        access_token=access_token,
    )
    if target is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target resident profile not found.",
            error_code="PROFILE_NOT_FOUND",
        )
    return repo.link_resident_apartment(
        user_id=target.id,
        email=target.email,
        apartment_id=payload.apartment_id,
        relationship=payload.relationship.value,
        require_unassigned=False,
        access_token=access_token,
    )
