"""Shared service-layer authorization and apartment resolution helpers."""

from fastapi import status

from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole


def require_roles(actor: CurrentUserResponse, allowed: set[UserRole], message: str) -> None:
    """Enforce server-validated role membership."""
    if actor.role not in allowed:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=message,
            error_code="FORBIDDEN_ROLE",
        )


def resolve_resident_apartment(
    actor: CurrentUserResponse,
    requested_apartment_id: str | None,
    repo: DataRepository,
    access_token: str | None = None,
) -> str:
    """Validate and resolve the active apartment ID for a resident action."""
    if requested_apartment_id is not None:
        if not repo.is_active_resident_of(actor.id, requested_apartment_id, access_token):
            raise ApiError(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not an active resident of the selected apartment.",
                error_code="APARTMENT_ACCESS_DENIED",
            )
        return requested_apartment_id

    if len(actor.apartments) == 1:
        return actor.apartments[0].id
    if len(actor.apartments) == 0:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active apartment is linked to your profile.",
            error_code="NO_ACTIVE_APARTMENT",
        )
    raise ApiError(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Multiple apartments are linked to your profile; please select apartment_id.",
        error_code="APARTMENT_REQUIRED",
    )
