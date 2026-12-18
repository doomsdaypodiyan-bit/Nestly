"""Complaint request and response schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ComplaintCategory(str, Enum):
    """Allowed complaint categories."""

    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    HVAC = "hvac"
    CLEANING = "cleaning"
    SECURITY = "security"
    ELEVATOR = "elevator"
    COMMON_AREA = "common_area"
    OTHER = "other"


class ComplaintPriority(str, Enum):
    """Complaint priority levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class ComplaintStatus(str, Enum):
    """Complaint lifecycle statuses."""

    SUBMITTED = "submitted"
    TRIAGED = "triaged"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    REJECTED = "rejected"


class ComplaintCreate(BaseModel):
    """Payload to submit a new resident complaint.

    Forbids untrusted client-supplied fields like resident_id or status.
    """

    model_config = ConfigDict(extra="forbid")

    category: ComplaintCategory
    description: str = Field(..., min_length=10, max_length=2000)
    apartment_id: UUID | None = None
    priority: ComplaintPriority = ComplaintPriority.MEDIUM

    @field_validator("description")
    @classmethod
    def strip_and_validate_description(cls, value: str) -> str:
        """Ensure description is not whitespace-only and has >= 10 trimmed chars."""
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Description must contain at least 10 non-whitespace characters.")
        return cleaned


class ComplaintResponse(BaseModel):
    """Persisted complaint record returned by the API."""

    id: str
    resident_id: str
    apartment_id: str
    apartment_label: str | None = None
    category: ComplaintCategory
    description: str
    priority: ComplaintPriority
    ai_suggested_priority: ComplaintPriority | None = None
    status: ComplaintStatus
    created_at: datetime
    updated_at: datetime


class ComplaintListResponse(BaseModel):
    """Paginated list of complaints."""

    items: list[ComplaintResponse]
    total: int
    limit: int
    offset: int
