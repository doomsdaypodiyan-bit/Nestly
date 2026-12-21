"""Resident dashboard, family members, activity feed, and community info schemas."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class FamilyRelationship(str, Enum):
    """Allowed family member relationships."""

    SPOUSE = "spouse"
    CHILD = "child"
    PARENT = "parent"
    SIBLING = "sibling"
    OTHER = "other"


class FamilyMemberCreate(BaseModel):
    """Payload to register a household family member."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=100)
    relationship: FamilyRelationship
    age: int | None = Field(default=None, ge=0, le=120)
    phone: str | None = Field(default=None, max_length=30)
    apartment_id: UUID | None = None

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must have at least 2 characters.")
        return cleaned


class FamilyMemberResponse(BaseModel):
    """Persisted family member record."""

    id: str
    resident_id: str
    apartment_id: str | None = None
    full_name: str
    relationship: FamilyRelationship
    age: int | None = None
    phone: str | None = None
    created_at: datetime


class NoticeCategory(str, Enum):
    """Community announcement categories."""

    GENERAL = "general"
    MAINTENANCE = "maintenance"
    SECURITY = "security"
    BILLING = "billing"
    URGENT = "urgent"


class CommunityNoticeCreate(BaseModel):
    """Admin payload to publish a community announcement."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=160)
    content: str = Field(..., min_length=5, max_length=2000)
    category: NoticeCategory = NoticeCategory.GENERAL
    pinned: bool = False


class CommunityNoticeResponse(BaseModel):
    """Community notice or announcement."""

    id: str
    title: str
    content: str
    category: NoticeCategory
    pinned: bool
    published_by: str | None = None
    created_at: datetime


class CommunityEventCreate(BaseModel):
    """Admin payload to publish an upcoming community event."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=160)
    description: str = Field(default="", max_length=1000)
    location: str = Field(..., min_length=2, max_length=160)
    event_date: datetime
    organizer: str = Field(default="Community Management", min_length=2, max_length=120)


class CommunityEventResponse(BaseModel):
    """Upcoming community event."""

    id: str
    title: str
    description: str
    location: str
    event_date: datetime
    organizer: str
    created_at: datetime


class CommunityContactCreate(BaseModel):
    """Admin payload to add an important community contact."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=120)
    role_title: str = Field(..., min_length=2, max_length=120)
    department: str = Field(..., min_length=2, max_length=80)
    phone: str = Field(..., min_length=3, max_length=40)
    email: str | None = Field(default=None, max_length=120)
    availability: str = Field(default="24/7", max_length=80)
    is_emergency: bool = False


class CommunityContactResponse(BaseModel):
    """Community directory or emergency contact."""

    id: str
    name: str
    role_title: str
    department: str
    phone: str
    email: str | None = None
    availability: str
    is_emergency: bool
    created_at: datetime


class CommunityInfoResponse(BaseModel):
    """Combined community announcements, events, and important contacts."""

    notices: list[CommunityNoticeResponse] = []
    events: list[CommunityEventResponse] = []
    contacts: list[CommunityContactResponse] = []


class ResidentActivityItem(BaseModel):
    """Normalized item in the resident's dynamic activity and service history."""

    id: str
    activity_type: str
    title: str
    description: str
    status: str
    timestamp: datetime
    metadata: dict[str, Any] = {}


class StatusBreakdownItem(BaseModel):
    """Count bucket for dashboard charts."""

    label: str
    count: int


class ResidentDashboardSummary(BaseModel):
    """Live database-backed resident dashboard KPIs and summaries."""

    total_family_members: int
    active_service_requests: int
    pending_maintenance_complaints: int
    upcoming_bookings: int
    unread_notifications: int
    complaint_status_breakdown: list[StatusBreakdownItem] = []
    complaint_category_breakdown: list[StatusBreakdownItem] = []
    recent_announcements: list[CommunityNoticeResponse] = []
    next_booking: dict[str, Any] | None = None
