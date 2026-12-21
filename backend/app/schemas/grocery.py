"""Grocery request, vendor, and group procurement schemas."""

from datetime import date, datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class GroceryRequestStatus(str, Enum):
    """Lifecycle states for resident grocery requests."""

    OPEN = "open"
    AGGREGATED = "aggregated"
    ORDERED = "ordered"
    CANCELLED = "cancelled"


class ParticipantApprovalDecision(str, Enum):
    """Explicit resident approval or rejection for their group order share."""

    APPROVED = "approved"
    REJECTED = "rejected"


class GroceryRequestCreate(BaseModel):
    """Payload to submit a resident grocery need."""

    model_config = ConfigDict(extra="forbid")

    product: str = Field(..., min_length=2, max_length=120)
    quantity: float = Field(..., gt=0, le=1000)
    unit: str = Field(..., min_length=1, max_length=30)
    requested_for: date
    apartment_id: UUID | None = None

    @field_validator("product", "unit")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned


class GroceryRequestResponse(BaseModel):
    """Persisted grocery request."""

    id: str
    resident_id: str
    apartment_id: str
    apartment_label: str | None = None
    product: str
    quantity: float
    unit: str
    requested_for: date
    status: GroceryRequestStatus
    created_at: datetime
    updated_at: datetime


class GroceryListResponse(BaseModel):
    """Paginated list of grocery requests."""

    items: list[GroceryRequestResponse]
    total: int
    limit: int
    offset: int


class VendorQuoteResponse(BaseModel):
    """Vendor quote clearly labeled with source_type ('real' or 'demo')."""

    id: str
    vendor_id: str
    product: str
    unit: str
    price: float
    availability: bool
    quote_time: datetime
    source_type: str


class VendorResponse(BaseModel):
    """Community grocery vendor."""

    id: str
    name: str
    location_area: str
    contact: str
    source: str
    active: bool


class GroupOrderItemResponse(BaseModel):
    """Line item within a group procurement proposal."""

    id: str
    product: str
    quantity: float
    unit: str
    unit_price: float
    line_total: float


class OrderParticipantResponse(BaseModel):
    """Resident share and explicit approval state."""

    id: str
    resident_id: str
    quantity_share: str
    amount_share: float
    approval_status: str
    approved_at: datetime | None = None


class GroupOrderResponse(BaseModel):
    """Group procurement proposal with clearly labeled simulated/real source."""

    id: str
    proposal_status: str
    vendor_id: str
    vendor_name: str | None = None
    total_estimate: float
    approval_status: str
    order_status: str
    source_type: str
    expires_at: datetime
    created_at: datetime
    items: list[GroupOrderItemResponse] = []
    participants: list[OrderParticipantResponse] = []


class GroupOrderApprovalRequest(BaseModel):
    """Explicit resident approval payload for a group procurement share."""

    model_config = ConfigDict(extra="forbid")

    decision: ParticipantApprovalDecision


class AggregatedDemandItem(BaseModel):
    """Normalized demand aggregate for a product and delivery date."""

    product: str
    normalized_unit: str
    total_quantity: float
    requested_for: date
    request_count: int
    resident_ids: list[str]
    request_ids: list[str]


class DemandAggregationResponse(BaseModel):
    """Aggregated grocery demand plus any unit mismatch warnings."""

    items: list[AggregatedDemandItem]
    unit_mismatches: list[str] = []


class VendorComparisonOption(BaseModel):
    """Comparable vendor option for a product."""

    vendor_id: str
    vendor_name: str
    location_area: str
    product: str
    unit: str
    unit_price: float
    available: bool
    quote_time: datetime
    source_type: str


class GroupOrderProposeRequest(BaseModel):
    """Admin request to generate a group procurement proposal."""

    model_config = ConfigDict(extra="forbid")

    vendor_id: UUID
    product: str = Field(..., min_length=2, max_length=120)
    requested_for: date | None = None
    expires_in_hours: int = Field(default=48, ge=1, le=168)


class GroupOrderStatusUpdate(BaseModel):
    """Admin update for delivery progression after approvals."""

    model_config = ConfigDict(extra="forbid")

    order_status: str = Field(
        ..., pattern="^(placed|confirmed|dispatched|delivered|cancelled)$"
    )


class GroupOrderPriceUpdate(BaseModel):
    """Admin update to quote price/quantity (invalidates stale participant approvals)."""

    model_config = ConfigDict(extra="forbid")

    total_estimate: float = Field(..., gt=0)
