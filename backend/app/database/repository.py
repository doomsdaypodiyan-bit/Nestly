"""Repository protocol and Supabase PostgREST implementation."""

from datetime import datetime, timezone
from typing import Any, Protocol
from fastapi import status

from app.core.config import Settings
from app.core.security import ApiError
from app.database.supabase_client import create_server_supabase_client
from app.schemas.auth import ApartmentSummary, CurrentUserResponse, UserRole
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintResponse,
    ComplaintStatus,
)


class DataRepository(Protocol):
    """Data access contract shared by Supabase and test repositories."""

    def get_user_profile(
        self,
        user_id: str,
        email: str | None,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        """Fetch user profile and active apartment memberships."""
        ...

    def is_active_resident_of(
        self,
        user_id: str,
        apartment_id: str,
        access_token: str | None = None,
    ) -> bool:
        """Return True if user has an active membership in the apartment."""
        ...

    def create_complaint(
        self,
        resident_id: str,
        apartment_id: str,
        category: ComplaintCategory,
        description: str,
        priority: ComplaintPriority,
        access_token: str | None = None,
    ) -> ComplaintResponse:
        """Persist a new complaint with status='submitted'."""
        ...

    def list_complaints(
        self,
        resident_id: str | None,
        complaint_status: ComplaintStatus | None,
        category: ComplaintCategory | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[ComplaintResponse], int]:
        """List complaints matching optional filters."""
        ...

    def get_complaint_by_id(
        self,
        complaint_id: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        """Fetch a single complaint by ID."""
        ...


def _format_apartment_label(apartment_row: dict[str, Any] | None) -> str | None:
    if not apartment_row:
        return None
    block = apartment_row.get("block")
    unit = apartment_row.get("unit_number")
    if block and unit:
        return f"Block {block} · {unit}"
    return None


def _map_complaint(row: dict[str, Any]) -> ComplaintResponse:
    apt = row.get("apartments")
    if isinstance(apt, list):
        apt = apt[0] if apt else None
    return ComplaintResponse(
        id=str(row["id"]),
        resident_id=str(row["resident_id"]),
        apartment_id=str(row["apartment_id"]),
        apartment_label=_format_apartment_label(apt),
        category=ComplaintCategory(row["category"]),
        description=row["description"],
        priority=ComplaintPriority(row["priority"]),
        ai_suggested_priority=(
            ComplaintPriority(row["ai_suggested_priority"])
            if row.get("ai_suggested_priority")
            else None
        ),
        status=ComplaintStatus(row["status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class SupabaseRepository:
    """Supabase PostgREST implementation of DataRepository."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _client(self, access_token: str | None = None):
        if not self._settings.supabase_configured:
            raise ApiError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase is not configured on the server.",
                error_code="SUPABASE_NOT_CONFIGURED",
            )
        return create_server_supabase_client(self._settings, access_token)

    def get_user_profile(
        self,
        user_id: str,
        email: str | None,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        client = self._client(access_token)
        profile_res = (
            client.table("profiles")
            .select("id, role, display_name, phone, created_at")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
        rows = profile_res.data or []
        if not rows:
            return None
        profile = rows[0]

        now_iso = datetime.now(timezone.utc).isoformat()
        ra_res = (
            client.table("resident_apartments")
            .select(
                "relationship, active_from, active_to, apartments(id, block, unit_number, status)"
            )
            .eq("resident_id", user_id)
            .lte("active_from", now_iso)
            .execute()
        )

        apartments: list[ApartmentSummary] = []
        for membership in ra_res.data or []:
            active_to = membership.get("active_to")
            if active_to and str(active_to) <= now_iso:
                continue
            apt = membership.get("apartments")
            if isinstance(apt, list):
                apt = apt[0] if apt else None
            if not apt:
                continue
            apartments.append(
                ApartmentSummary(
                    id=str(apt["id"]),
                    block=apt["block"],
                    unit_number=apt["unit_number"],
                    status=apt["status"],
                    relationship=membership["relationship"],
                )
            )

        return CurrentUserResponse(
            id=str(profile["id"]),
            email=email,
            role=UserRole(profile["role"]),
            display_name=profile["display_name"],
            phone=profile.get("phone"),
            created_at=profile["created_at"],
            apartments=apartments,
        )

    def is_active_resident_of(
        self,
        user_id: str,
        apartment_id: str,
        access_token: str | None = None,
    ) -> bool:
        client = self._client(access_token)
        now_iso = datetime.now(timezone.utc).isoformat()
        res = (
            client.table("resident_apartments")
            .select("id, active_to")
            .eq("resident_id", user_id)
            .eq("apartment_id", apartment_id)
            .lte("active_from", now_iso)
            .execute()
        )
        for row in res.data or []:
            active_to = row.get("active_to")
            if not active_to or str(active_to) > now_iso:
                return True
        return False

    def create_complaint(
        self,
        resident_id: str,
        apartment_id: str,
        category: ComplaintCategory,
        description: str,
        priority: ComplaintPriority,
        access_token: str | None = None,
    ) -> ComplaintResponse:
        client = self._client(access_token)
        insert_res = (
            client.table("complaints")
            .insert(
                {
                    "resident_id": resident_id,
                    "apartment_id": apartment_id,
                    "category": category.value,
                    "description": description,
                    "priority": priority.value,
                    "status": ComplaintStatus.SUBMITTED.value,
                }
            )
            .execute()
        )
        if not insert_res.data:
            raise ApiError(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to persist complaint record.",
                error_code="COMPLAINT_CREATE_FAILED",
            )
        created_id = str(insert_res.data[0]["id"])
        created = self.get_complaint_by_id(created_id, access_token)
        if not created:
            return _map_complaint(insert_res.data[0])
        return created

    def list_complaints(
        self,
        resident_id: str | None,
        complaint_status: ComplaintStatus | None,
        category: ComplaintCategory | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[ComplaintResponse], int]:
        client = self._client(access_token)
        query = client.table("complaints").select(
            "id, resident_id, apartment_id, category, description, priority, "
            "ai_suggested_priority, status, created_at, updated_at, "
            "apartments(block, unit_number)",
            count="exact",
        )
        if resident_id is not None:
            query = query.eq("resident_id", resident_id)
        if complaint_status is not None:
            query = query.eq("status", complaint_status.value)
        if category is not None:
            query = query.eq("category", category.value)

        res = (
            query.order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        items = [_map_complaint(row) for row in (res.data or [])]
        total = res.count if res.count is not None else len(items)
        return items, total

    def get_complaint_by_id(
        self,
        complaint_id: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        client = self._client(access_token)
        res = (
            client.table("complaints")
            .select(
                "id, resident_id, apartment_id, category, description, priority, "
                "ai_suggested_priority, status, created_at, updated_at, "
                "apartments(block, unit_number)"
            )
            .eq("id", complaint_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        if not rows:
            return None
        return _map_complaint(rows[0])
