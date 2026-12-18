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


class ApprovalDecision(str, Enum):
    """Authenticated resident decision."""

    APPROVED = "approved"
    REJECTED = "rejected"


class VisitorCreate(BaseModel):
    """Payload to register an expected visitor."""

    model_config = ConfigDict(extra="forbid")

    host_apartment_id: UUID
    visitor_name: str = Field(..., min_length=2, max_length=120)
    purpose: str = Field(..., min_length=3, max_length=300)
    expected_at: datetime
    expiry_at: datetime

    @model_validator(mode="after")
    def validate_window(self) -> "VisitorCreate":
        self.visitor_name = self.visitor_name.strip()
        self.purpose = self.purpose.strip()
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
    guard_profile_id: str
    event_type: str
    event_at: datetime


class VisitorResponse(BaseModel):
    """Visitor request with host apartment metadata."""

    id: str
    host_apartment_id: str
    apartment_label: str | None = None
    visitor_name: str
    purpose: str
    expected_at: datetime
    expiry_at: datetime
    status: VisitorStatus
    created_by: str
    created_at: datetime
    updated_at: datetime


class VisitorListResponse(BaseModel):
    """Paginated list of visitors."""

    items: list[VisitorResponse]
    total: int
    limit: int
    offset: int
