"""Authentication and profile schemas."""

import re
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserRole(str, Enum):
    """Authoritative server-side community roles."""

    RESIDENT = "resident"
    ADMIN = "admin"
    SECURITY = "security"
    MAINTENANCE = "maintenance"

    @classmethod
    def _missing_(cls, value: object) -> "UserRole | None":
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized == "technician":
                return cls.MAINTENANCE
            for member in cls:
                if member.value == normalized:
                    return member
        return None


class AccountStatus(str, Enum):
    """Authoritative account lifecycle statuses."""

    PENDING = "pending"
    ACTIVE = "active"
    REJECTED = "rejected"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"


class StaffInviteRole(str, Enum):
    """Roles that an admin can invite via staff onboarding."""

    SECURITY = "security"
    MAINTENANCE = "maintenance"


class ApartmentRelationship(str, Enum):
    """Supported resident-to-apartment relationships."""

    OWNER = "owner"
    TENANT = "tenant"
    FAMILY = "family"


class ResidentApartmentLinkRequest(BaseModel):
    """Request for a resident without a unit to link an available apartment."""

    model_config = ConfigDict(extra="forbid")

    apartment_id: str = Field(min_length=1)
    relationship: ApartmentRelationship = ApartmentRelationship.OWNER


class AdminApartmentAssignRequest(BaseModel):
    """Admin request to link a resident profile to any apartment unit."""

    model_config = ConfigDict(extra="forbid")

    resident_id: str = Field(min_length=1)
    apartment_id: str = Field(min_length=1)
    relationship: ApartmentRelationship = ApartmentRelationship.OWNER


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
    """Allowed profile fields a user can update (role & status are forbidden)."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    avatar_url: str | None = Field(default=None, max_length=350000)
    skills: list[str] | None = Field(default=None, max_length=15)


class StaffInviteCreate(BaseModel):
    """Payload for an admin to invite Security or Maintenance staff."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    role: StaffInviteRole
    display_name: str | None = Field(default=None, min_length=2, max_length=100)
    skills: list[str] = Field(default_factory=list, max_length=15)
    redirect_url: str | None = Field(default=None, max_length=500)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned


class StaffInviteResponse(BaseModel):
    """Staff invitation record returned to Admin User Management."""

    id: str
    email: str
    invited_role: UserRole
    display_name: str | None = None
    skills: list[str] = []
    invited_by: str | None = None
    status: str
    email_sent: bool = False
    note: str | None = None
    expires_at: datetime
    created_at: datetime


class AdminUserStatusUpdate(BaseModel):
    """Admin payload to approve, reject, suspend, or deactivate an account."""

    model_config = ConfigDict(extra="forbid")

    status: AccountStatus
    reason: str | None = Field(default=None, max_length=500)


class AdminUserRoleUpdate(BaseModel):
    """Admin payload to assign or change a user's community role."""

    model_config = ConfigDict(extra="forbid")

    role: UserRole
    skills: list[str] | None = Field(default=None, max_length=15)


class CurrentUserResponse(BaseModel):
    """Server-validated authenticated user profile and household memberships."""

    id: str
    email: str | None = None
    role: UserRole
    status: AccountStatus = AccountStatus.ACTIVE
    email_verified: bool = True
    profile_completed: bool = True
    invited_role: UserRole | None = None
    status_reason: str | None = None
    skills: list[str] = []
    display_name: str
    phone: str | None = None
    avatar_url: str | None = None
    created_at: datetime
    apartments: list[ApartmentSummary] = []


class AdminUserDirectoryResponse(BaseModel):
    """Combined user directory and staff invitations for Admin User Management."""

    users: list[CurrentUserResponse]
    invitations: list[StaffInviteResponse]
