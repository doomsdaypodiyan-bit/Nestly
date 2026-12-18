"""Authentication and profile schemas."""

from datetime import datetime
from enum import Enum
from pydantic import BaseModel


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
    status: str
    relationship: str


class CurrentUserResponse(BaseModel):
    """Server-validated authenticated user profile and household memberships."""

    id: str
    email: str | None = None
    role: UserRole
    display_name: str
    phone: str | None = None
    created_at: datetime
    apartments: list[ApartmentSummary] = []
