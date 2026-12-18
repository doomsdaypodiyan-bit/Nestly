"""Supabase client factory for server-side database operations."""

from supabase import Client, create_client
from supabase.lib.client_options import SyncClientOptions

from app.core.config import Settings


def _has_service_role_key(settings: Settings) -> bool:
    key = settings.supabase_service_role_key.strip()
    return bool(key and "your-supabase-service-role-key" not in key)


def create_server_supabase_client(
    settings: Settings,
    user_access_token: str | None = None,
) -> Client:
    """Create a Supabase client for server-side queries.

    Uses SUPABASE_SERVICE_ROLE_KEY when available (with authorization enforced
    in FastAPI service code). Falls back to SUPABASE_ANON_KEY scoped to the
    caller's JWT so Postgres RLS policies remain enforced.
    """
    if _has_service_role_key(settings):
        return create_client(
            settings.supabase_url,
            settings.supabase_service_role_key,
            options=SyncClientOptions(
                auto_refresh_token=False,
                persist_session=False,
            ),
        )

    headers: dict[str, str] = {}
    if user_access_token:
        headers["Authorization"] = f"Bearer {user_access_token}"

    return create_client(
        settings.supabase_url,
        settings.supabase_anon_key,
        options=SyncClientOptions(
            headers=headers,
            auto_refresh_token=False,
            persist_session=False,
        ),
    )
