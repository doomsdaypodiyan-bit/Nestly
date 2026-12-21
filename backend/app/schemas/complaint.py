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
    image_urls: list[str] = Field(default_factory=list, max_length=3)

    @field_validator("description")
    @classmethod
    def strip_and_validate_description(cls, value: str) -> str:
        """Ensure description is not whitespace-only and has >= 10 trimmed chars."""
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Description must contain at least 10 non-whitespace characters.")
        return cleaned

    @field_validator("image_urls")
    @classmethod
    def validate_image_urls(cls, values: list[str]) -> list[str]:
        """Validate attachment strings are safe HTTP(S) or image data URIs."""
        cleaned: list[str] = []
        for raw in values:
            val = raw.strip()
            if not val:
                continue
            if not (
                val.startswith("https://")
                or val.startswith("http://")
                or val.startswith("data:image/")
            ):
                raise ValueError(
                    "Image attachments must be http(s) URLs or image data URIs."
                )
            if len(val) > 350000:
                raise ValueError("Attached image payload is too large (max ~250 KB).")
            cleaned.append(val)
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
    ai_suggested_category: ComplaintCategory | None = None
    ai_confidence: float | None = None
    ai_reason: str | None = None
    status: ComplaintStatus
    image_urls: list[str] = Field(default_factory=list)
    resolution_confirmed_by: str | None = None
    resolution_confirmed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ComplaintListResponse(BaseModel):
    """Paginated list of complaints."""

    items: list[ComplaintResponse]
    total: int
    limit: int
    offset: int


class ComplaintUpdate(BaseModel):
    """Admin-only complaint status/priority update."""

    model_config = ConfigDict(extra="forbid")

    status: ComplaintStatus | None = None
    priority: ComplaintPriority | None = None


class TechnicianResponse(BaseModel):
    """Technician directory record."""

    id: str
    profile_id: str
    display_name: str
    skills: list[str]
    availability_status: str
    active: bool


class WorkOrderStatus(str, Enum):
    """Work order lifecycle statuses."""

    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class WorkOrderCreate(BaseModel):
    """Payload for admin to assign a technician to a complaint."""

    model_config = ConfigDict(extra="forbid")

    complaint_id: UUID
    technician_id: UUID


class WorkOrderStatusUpdate(BaseModel):
    """Payload for technician/admin to update work order progress."""

    model_config = ConfigDict(extra="forbid")

    status: WorkOrderStatus
    resolution_note: str | None = Field(default=None, max_length=1000)


class WorkOrderResponse(BaseModel):
    """Persisted maintenance work order."""

    id: str
    complaint_id: str
    technician_id: str
    technician_name: str | None = None
    assigned_by: str
    status: WorkOrderStatus
    assigned_at: datetime
    resolved_at: datetime | None = None
    resolution_note: str | None = None
    complaint_description: str | None = None
    complaint_category: ComplaintCategory | None = None
    apartment_label: str | None = None


class WorkOrderListResponse(BaseModel):
    """Paginated list of work orders."""

    items: list[WorkOrderResponse]
    total: int
    limit: int
    offset: int


class ComplaintClassificationResponse(BaseModel):
    """Advisory AI classification & urgency suggestion (kept separate from operational status)."""

    complaint_id: str
    suggested_category: ComplaintCategory
    suggested_priority: ComplaintPriority
    confidence: float
    reason: str
    requires_human_review: bool
    source: str


class EligibleTechnicianResponse(BaseModel):
    """Technician ranked by skill match and current workload."""

    technician: TechnicianResponse
    skill_match: bool
    active_workload: int


class ConfirmResolutionRequest(BaseModel):
    """Resident/admin resolution confirmation payload."""

    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=500)
