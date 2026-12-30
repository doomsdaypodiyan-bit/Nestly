"""Authenticated identity and profile routes."""

from typing import Annotated
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import (
    AdminApartmentAssignRequest,
    ApartmentRecord,
    CurrentUserResponse,
    ProfileUpdate,
    ResidentApartmentLinkRequest,
)
from app.schemas.common import ErrorResponse
from app.services import auth_service

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Get current authenticated user and server-validated role",
)
def read_me(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
) -> CurrentUserResponse:
    """Return the authenticated user's profile, role, and active apartments."""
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
    """Return the authenticated user's profile, role, and active apartments."""
    return current_user


@router.patch(
    "/profile",
    response_model=CurrentUserResponse,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Update allowed profile fields (display_name, phone)",
)
def update_profile(
    payload: ProfileUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> CurrentUserResponse:
    """Update display_name or phone without ever allowing role changes."""
    return auth_service.update_own_profile(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/apartments",
    response_model=list[ApartmentRecord],
    responses={401: {"model": ErrorResponse}},
    summary="List apartments permitted for the authenticated user",
)
def list_apartments(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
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
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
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
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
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
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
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
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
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
