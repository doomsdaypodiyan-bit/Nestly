"""Security exceptions and Supabase JWT authentication helpers."""

from dataclasses import dataclass
from fastapi import HTTPException, status
from supabase import Client, create_client

from app.core.config import Settings


class ApiError(HTTPException):
    """HTTPException carrying a machine-readable error_code."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        error_code: str,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.error_code = error_code


@dataclass(frozen=True)
class AuthenticatedIdentity:
    """Verified identity extracted from a Supabase Auth JWT."""

    user_id: str
    email: str | None
    access_token: str
    display_name: str | None = None
    avatar_url: str | None = None
    email_verified: bool = True


def _extract_profile_metadata(user: object) -> tuple[str | None, str | None]:
    """Extract safe display metadata from Supabase Auth user_metadata (never role)."""
    meta = getattr(user, "user_metadata", None)
    if not isinstance(meta, dict):
        return None, None
    raw_name = (
        meta.get("display_name")
        or meta.get("full_name")
        or meta.get("name")
        or ""
    )
    raw_avatar = meta.get("avatar_url") or meta.get("picture") or ""
    display_name = str(raw_name).strip()[:100] or None
    avatar_url = str(raw_avatar).strip() or None
    return display_name, avatar_url


class TokenVerifier:
    """Verifies Bearer JWTs against Supabase Auth."""

    def verify(self, token: str, settings: Settings) -> AuthenticatedIdentity:
        """Validate JWT via Supabase Auth and return verified identity."""
        if not settings.supabase_configured:
            raise ApiError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase authentication is not configured on the server.",
                error_code="SUPABASE_NOT_CONFIGURED",
            )

        try:
            client: Client = create_client(
                settings.supabase_url,
                settings.supabase_anon_key,
            )
            response = client.auth.get_user(token)
        except Exception as exc:
            raise ApiError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
                error_code="INVALID_TOKEN",
            ) from exc

        user = getattr(response, "user", None)
        if user is None or not getattr(user, "id", None):
            raise ApiError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication token did not resolve to a valid user.",
                error_code="INVALID_TOKEN",
            )

        display_name, avatar_url = _extract_profile_metadata(user)
        email_verified = bool(
            getattr(user, "email_confirmed_at", None)
            or getattr(user, "confirmed_at", None)
        )
        return AuthenticatedIdentity(
            user_id=str(user.id),
            email=getattr(user, "email", None),
            access_token=token,
            display_name=display_name,
            avatar_url=avatar_url,
            email_verified=email_verified,
        )
