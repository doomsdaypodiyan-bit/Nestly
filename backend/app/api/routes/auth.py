"""Authenticated identity and profile routes."""

from typing import Annotated
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse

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
