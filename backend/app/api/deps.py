"""FastAPI dependency providers."""

from typing import Annotated
from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.security import ApiError, AuthenticatedIdentity, TokenVerifier
from app.database.repository import DataRepository, SupabaseRepository
from app.schemas.auth import AccountStatus, CurrentUserResponse
from app.services.auth_service import resolve_current_user

bearer_scheme = HTTPBearer(auto_error=False)


def get_token_verifier() -> TokenVerifier:
    """Return the active JWT verifier."""
    return TokenVerifier()


def get_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DataRepository:
    """Return the active data repository."""
    return SupabaseRepository(settings)


def get_identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> AuthenticatedIdentity:
    """Extract and verify the Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise ApiError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Bearer authorization header.",
            error_code="AUTH_REQUIRED",
        )
    return verifier.verify(credentials.credentials, settings)


def get_current_user(
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CurrentUserResponse:
    """Resolve authenticated user profile and server-authoritative role."""
    return resolve_current_user(identity, repo)


def get_active_user(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
) -> CurrentUserResponse:
    """Require that the authenticated user account has active status."""
    if current_user.status != AccountStatus.ACTIVE:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account status is '{current_user.status.value}'. Active account approval is required.",
            error_code="ACCOUNT_NOT_ACTIVE",
        )
    return current_user
