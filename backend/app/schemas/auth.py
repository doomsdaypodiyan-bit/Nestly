"""Authentication and profile schemas."""

from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field


class UserRole(str, Enum):
    """Authoritative server-side community roles."""

    RESIDENT = "resident"
    ADMIN = "admin"
    SECURITY = "security"
    TECHNICIAN = "technician"


class ApartmentSummary(BaseModel):
    """Apartment linked to a resident profile."""

    id: str
    block: str
    unit_number: str
    floor_number: int | None = None
    status: str
    relationship: str


class ApartmentRecord(BaseModel):
    """Community apartment unit."""

    id: str
    block: str
    unit_number: str
    floor_number: int | None = None
    status: str


class ProfileUpdate(BaseModel):
    """Allowed profile fields a user can update (role is forbidden)."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    avatar_url: str | None = Field(default=None, max_length=350000)


class CurrentUserResponse(BaseModel):
    """Server-validated authenticated user profile and household memberships."""

    id: str
    email: str | None = None
    role: UserRole
    display_name: str
    phone: str | None = None
    avatar_url: str | None = None
    created_at: datetime
    apartments: list[ApartmentSummary] = []
