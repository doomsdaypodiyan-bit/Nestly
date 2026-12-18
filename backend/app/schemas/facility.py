"""Facility catalogue and booking schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookingStatus(str, Enum):
    """Booking lifecycle statuses."""

    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class FacilityResponse(BaseModel):
    """Community facility metadata."""

    id: str
    name: str
    description: str
    capacity: int
    opening_hours: dict[str, str]
    booking_duration_minutes: int
    active: bool


class BookingCreate(BaseModel):
    """Payload to reserve a facility time window."""

    model_config = ConfigDict(extra="forbid")

    facility_id: UUID
    start_at: datetime
    end_at: datetime
    purpose: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def validate_times(self) -> "BookingCreate":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at.")
        return self


class BookingResponse(BaseModel):
    """Persisted facility booking."""

    id: str
    facility_id: str
    facility_name: str | None = None
    resident_id: str
    start_at: datetime
    end_at: datetime
    purpose: str | None = None
    status: BookingStatus
    created_at: datetime


class BookingListResponse(BaseModel):
    """Paginated list of bookings."""

    items: list[BookingResponse]
    total: int
    limit: int
    offset: int


class FacilityAvailabilityResponse(BaseModel):
    """Facility availability summary for a given date."""

    facility: FacilityResponse
    date: str
    confirmed_bookings: list[BookingResponse]
