"""Authentication and profile resolution service."""

from fastapi import status

from app.core.security import ApiError, AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import ApartmentRecord, CurrentUserResponse, ProfileUpdate, UserRole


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
