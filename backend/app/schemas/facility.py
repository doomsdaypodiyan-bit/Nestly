"""Facility catalogue, availability slots, booking workflow, and admin management schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookingStatus(str, Enum):
    """Booking lifecycle statuses."""

    PENDING_APPROVAL = "pending_approval"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class FacilityCreate(BaseModel):
    """Admin payload to create a community facility."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(default="clubhouse", min_length=2, max_length=40)
    description: str = Field(default="", max_length=1000)
    location: str = Field(default="Community Amenity Wing", min_length=2, max_length=160)
    capacity: int = Field(..., ge=1, le=1000)
    opening_hours: dict[str, str] = Field(
        default_factory=lambda: {"open": "06:00", "close": "22:00"}
    )
    booking_duration_minutes: int = Field(default=60, ge=15, le=720)
    booking_charge: float = Field(default=0.0, ge=0.0, le=100000.0)
    booking_rules: str = Field(
        default="Please vacate on time and keep the facility clean.",
        max_length=1000,
    )
    requires_approval: bool = False
    max_advance_days: int = Field(default=30, ge=1, le=365)
    min_cancel_hours: int = Field(default=2, ge=0, le=168)
    blocked_dates: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list, max_length=4)
    active: bool = True


class FacilityUpdate(BaseModel):
    """Admin payload to update a facility configuration."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    category: str | None = Field(default=None, min_length=2, max_length=40)
    description: str | None = Field(default=None, max_length=1000)
    location: str | None = Field(default=None, min_length=2, max_length=160)
    capacity: int | None = Field(default=None, ge=1, le=1000)
    opening_hours: dict[str, str] | None = None
    booking_duration_minutes: int | None = Field(default=None, ge=15, le=720)
    booking_charge: float | None = Field(default=None, ge=0.0, le=100000.0)
    booking_rules: str | None = Field(default=None, max_length=1000)
    requires_approval: bool | None = None
    max_advance_days: int | None = Field(default=None, ge=1, le=365)
    min_cancel_hours: int | None = Field(default=None, ge=0, le=168)
    blocked_dates: list[str] | None = None
    image_urls: list[str] | None = None
    active: bool | None = None


class FacilityResponse(BaseModel):
    """Community facility metadata and booking policies."""

    id: str
    name: str
    category: str = "clubhouse"
    description: str
    location: str = "Community Amenity Wing"
    image_urls: list[str] = Field(default_factory=list)
    capacity: int
    opening_hours: dict[str, str]
    booking_duration_minutes: int
    booking_charge: float = 0.0
    booking_rules: str = "Please vacate on time and keep the facility clean."
    requires_approval: bool = False
    max_advance_days: int = 30
    min_cancel_hours: int = 2
    blocked_dates: list[str] = Field(default_factory=list)
    active: bool


class BookingCreate(BaseModel):
    """Payload to reserve a facility time window."""

    model_config = ConfigDict(extra="forbid")

    facility_id: UUID
    start_at: datetime
    end_at: datetime
    participants_count: int = Field(default=1, ge=1, le=1000)
    purpose: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def validate_times(self) -> "BookingCreate":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at.")
        return self


class BookingDecisionRequest(BaseModel):
    """Admin decision on a booking requiring approval."""

    model_config = ConfigDict(extra="forbid")

    decision: str = Field(..., pattern="^(approved|rejected)$")
    note: str | None = Field(default=None, max_length=300)


class BookingResponse(BaseModel):
    """Persisted facility booking."""

    id: str
    facility_id: str
    facility_name: str | None = None
    resident_id: str
    start_at: datetime
    end_at: datetime
    participants_count: int = 1
    purpose: str | None = None
    booking_reference: str | None = None
    approval_note: str | None = None
    status: BookingStatus
    created_at: datetime


class BookingListResponse(BaseModel):
    """Paginated list of bookings."""

    items: list[BookingResponse]
    total: int
    limit: int
    offset: int


class TimeSlotSummary(BaseModel):
    """Computed time slot for one facility on a specific UTC date."""

    start_at: datetime
    end_at: datetime
    label: str
    available: bool
    status_reason: str | None = None


class FacilityAvailabilityResponse(BaseModel):
    """Facility availability summary and computed time slots for a given date."""

    facility: FacilityResponse
    date: str
    is_blocked_date: bool = False
    confirmed_bookings: list[BookingResponse]
    time_slots: list[TimeSlotSummary] = Field(default_factory=list)


class WeeklyAvailabilityDay(BaseModel):
    """One day in the 7-day facility availability calendar."""

    date: str
    is_blocked_date: bool = False
    available_slots: int
    total_slots: int
    booked_count: int


class FacilityWeeklyAvailabilityResponse(BaseModel):
    """7-day availability summary for a facility."""

    facility: FacilityResponse
    start_date: str
    days: list[WeeklyAvailabilityDay]
