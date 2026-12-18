"""Authentication and profile resolution service."""

from fastapi import status

from app.core.security import ApiError, AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse


def resolve_current_user(
    identity: AuthenticatedIdentity,
    repo: DataRepository,
) -> CurrentUserResponse:
    """Load the authoritative server-side user profile and apartments."""
    profile = repo.get_user_profile(
        user_id=identity.user_id,
        email=identity.email,
        access_token=identity.access_token,
    )
    if profile is None:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated user does not have a provisioned Nestly profile.",
            error_code="PROFILE_NOT_FOUND",
        )
    return profile
