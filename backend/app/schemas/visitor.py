"""Visitor and security gate schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class VisitorStatus(str, Enum):
    """Lifecycle states for a visitor request."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"


class VisitorCategory(str, Enum):
    """Allowed visitor entry categories."""

    GUEST = "guest"
    DELIVERY = "delivery"
    CAB = "cab"
    SERVICE_PROVIDER = "service_provider"
    OTHER = "other"


class ApprovalDecision(str, Enum):
    """Authenticated resident decision."""

    APPROVED = "approved"
    REJECTED = "rejected"


class VisitorCreate(BaseModel):
    """Payload to register an expected or walk-in visitor."""

    model_config = ConfigDict(extra="forbid")

    host_apartment_id: UUID
    visitor_name: str = Field(..., min_length=2, max_length=120)
    mobile_number: str | None = Field(default=None, max_length=30)
    visitor_category: VisitorCategory = VisitorCategory.GUEST
    resident_name: str | None = Field(default=None, max_length=120)
    purpose: str = Field(..., min_length=3, max_length=300)
    vehicle_number: str | None = Field(default=None, max_length=30)
    photo_url: str | None = Field(default=None, max_length=350000)
    expected_at: datetime
    expiry_at: datetime

    @model_validator(mode="after")
    def validate_window(self) -> "VisitorCreate":
        self.visitor_name = self.visitor_name.strip()
        self.purpose = self.purpose.strip()
        if self.mobile_number is not None:
            self.mobile_number = self.mobile_number.strip() or None
        if self.resident_name is not None:
            self.resident_name = self.resident_name.strip() or None
        if self.vehicle_number is not None:
            self.vehicle_number = self.vehicle_number.strip().upper() or None
        if self.photo_url is not None:
            raw_photo = self.photo_url.strip()
            if raw_photo and not (
                raw_photo.startswith("https://")
                or raw_photo.startswith("http://")
                or raw_photo.startswith("data:image/")
            ):
                raise ValueError("Visitor photo must be an http(s) URL or image data URI.")
            self.photo_url = raw_photo or None
        if len(self.visitor_name) < 2:
            raise ValueError("Visitor name must be at least 2 characters.")
        if len(self.purpose) < 3:
            raise ValueError("Purpose must be at least 3 characters.")
        if self.expiry_at <= self.expected_at:
            raise ValueError("expiry_at must be after expected_at.")
        return self


class VisitorApprovalRequest(BaseModel):
    """Authenticated resident approval/rejection payload."""

    model_config = ConfigDict(extra="forbid")

    decision: ApprovalDecision
    note: str | None = Field(default=None, max_length=300)


class VisitorEntryLogResponse(BaseModel):
    """Gate entry/exit audit record."""

    id: str
    visitor_id: str
    visitor_name: str | None = None
    apartment_label: str | None = None
    entry_reference: str | None = None
    guard_profile_id: str
    event_type: str
    event_at: datetime


class VisitorResponse(BaseModel):
    """Visitor request with host apartment metadata and gate timestamps."""

    id: str
    host_apartment_id: str
    apartment_label: str | None = None
    visitor_name: str
    mobile_number: str | None = None
    visitor_category: VisitorCategory = VisitorCategory.GUEST
    resident_name: str | None = None
    purpose: str
    vehicle_number: str | None = None
    photo_url: str | None = None
    entry_reference: str | None = None
    expected_at: datetime
    expiry_at: datetime
    status: VisitorStatus
    checked_in_at: datetime | None = None
    checked_out_at: datetime | None = None
    created_by: str
    created_at: datetime
    updated_at: datetime


class VisitorListResponse(BaseModel):
    """Paginated list of visitors."""

    items: list[VisitorResponse]
    total: int
    limit: int
    offset: int
