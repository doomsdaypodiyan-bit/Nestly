"""Grocery marketplace, shopping cart, individual orders, and AI group campaign schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class GroceryCategoryResponse(BaseModel):
    """Grocery product category."""

    id: str
    slug: str
    name: str
    description: str
    sort_order: int = 0


class GroceryProductCreate(BaseModel):
    """Admin payload to create a grocery marketplace product."""

    model_config = ConfigDict(extra="forbid")

    category_id: UUID
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=600)
    unit: str = Field(..., min_length=1, max_length=30)
    price: float = Field(..., ge=0.0, le=100000.0)
    bulk_price: float = Field(..., ge=0.0, le=100000.0)
    min_bulk_quantity: float = Field(default=10.0, gt=0, le=10000.0)
    stock_quantity: float = Field(default=50.0, ge=0.0, le=100000.0)
    image_url: str | None = Field(default=None, max_length=350000)
    active: bool = True


class GroceryProductUpdate(BaseModel):
    """Admin payload to update a product's details, price, or stock."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=600)
    unit: str | None = Field(default=None, min_length=1, max_length=30)
    price: float | None = Field(default=None, ge=0.0, le=100000.0)
    bulk_price: float | None = Field(default=None, ge=0.0, le=100000.0)
    min_bulk_quantity: float | None = Field(default=None, gt=0, le=10000.0)
    stock_quantity: float | None = Field(default=None, ge=0.0, le=100000.0)
    image_url: str | None = Field(default=None, max_length=350000)
    active: bool | None = None


class GroceryProductResponse(BaseModel):
    """Grocery product with category and live inventory count."""

    id: str
    category_id: str
    category_slug: str | None = None
    category_name: str | None = None
    name: str
    description: str
    unit: str
    price: float
    bulk_price: float
    min_bulk_quantity: float
    stock_quantity: float
    reserved_quantity: float = 0.0
    image_url: str | None = None
    active: bool


class CartItemAddRequest(BaseModel):
    """Payload to add a product to the resident's shopping cart."""

    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    quantity: float = Field(..., gt=0, le=500)


class CartItemUpdateRequest(BaseModel):
    """Payload to update cart item quantity (0 removes)."""

    model_config = ConfigDict(extra="forbid")

    quantity: float = Field(..., ge=0, le=500)


class CartItemResponse(BaseModel):
    """Shopping cart item enriched with live DB price and stock."""

    id: str
    product_id: str
    product_name: str
    unit: str
    unit_price: float
    quantity: float
    line_total: float
    stock_quantity: float
    image_url: str | None = None


class ShoppingCartResponse(BaseModel):
    """Resident shopping cart with deterministic subtotal, delivery charge, and total."""

    items: list[CartItemResponse] = []
    item_count: int = 0
    subtotal: float = 0.0
    delivery_charge: float = 0.0
    total_price: float = 0.0


class FulfillmentType(str, Enum):
    """Individual grocery order fulfillment mode."""

    DELIVERY = "delivery"
    COLLECTION = "collection"


class MarketplaceOrderStatus(str, Enum):
    """Individual grocery order lifecycle statuses."""

    ORDER_PLACED = "order_placed"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    READY_FOR_DELIVERY = "ready_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class GroceryOrderCreate(BaseModel):
    """Confirm cart into a persisted individual grocery order."""

    model_config = ConfigDict(extra="forbid")

    fulfillment_type: FulfillmentType = FulfillmentType.DELIVERY
    apartment_id: UUID | None = None
    notes: str | None = Field(default=None, max_length=300)


class GroceryOrderStatusUpdate(BaseModel):
    """Update individual order lifecycle status."""

    model_config = ConfigDict(extra="forbid")

    status: MarketplaceOrderStatus


class GroceryOrderItemResponse(BaseModel):
    """Line item in a confirmed grocery order."""

    id: str
    product_id: str
    product_name: str
    unit: str
    quantity: float
    unit_price: float
    line_total: float


class GroceryOrderResponse(BaseModel):
    """Persisted individual grocery order."""

    id: str
    order_reference: str
    resident_id: str
    apartment_id: str
    apartment_label: str | None = None
    fulfillment_type: FulfillmentType
    subtotal: float
    delivery_charge: float
    total_price: float
    status: MarketplaceOrderStatus
    notes: str | None = None
    created_at: datetime
    items: list[GroceryOrderItemResponse] = []


class CampaignStatus(str, Enum):
    """Group purchase campaign lifecycle."""

    OPEN = "open"
    TARGET_REACHED = "target_reached"
    ADMIN_APPROVED = "admin_approved"
    ORDERED = "ordered"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class GroupCampaignCreate(BaseModel):
    """Admin (or AI recommendation approved by admin) payload to launch a bulk campaign."""

    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    title: str | None = Field(default=None, max_length=160)
    target_quantity: float | None = Field(default=None, gt=0, le=10000)
    expires_in_hours: int = Field(default=72, ge=1, le=336)
    recommended_by_ai: bool = False
    ai_rationale: str | None = Field(default=None, max_length=500)


class GroupCampaignJoinRequest(BaseModel):
    """Resident request to join or update their quantity in a group purchase campaign."""

    model_config = ConfigDict(extra="forbid")

    quantity: float = Field(..., gt=0, le=500)


class GroupCampaignStatusUpdate(BaseModel):
    """Admin update for bulk campaign progression."""

    model_config = ConfigDict(extra="forbid")

    status: CampaignStatus


class GroupCampaignParticipantResponse(BaseModel):
    """Participant share in a group purchase campaign."""

    id: str
    resident_id: str
    quantity: float
    estimated_cost: float
    approval_status: str
    joined_at: datetime


class GroupCampaignResponse(BaseModel):
    """Intelligent community group purchase campaign."""

    id: str
    campaign_reference: str
    product_id: str
    product_name: str | None = None
    title: str
    target_quantity: float
    current_quantity: float
    progress_percent: float
    unit: str
    unit_price: float
    bulk_unit_price: float
    savings_percent: float
    status: CampaignStatus
    recommended_by_ai: bool
    ai_rationale: str | None = None
    expires_at: datetime
    approved_by: str | None = None
    approved_at: datetime | None = None
    created_at: datetime
    participants: list[GroupCampaignParticipantResponse] = []


class AIDemandRecommendation(BaseModel):
    """Data-backed bulk buying recommendation generated by AI Grocery Agent tools."""

    product_id: str | None = None
    product_name: str
    unit: str
    combined_demand_quantity: float
    request_count: int
    unique_residents: int
    min_bulk_quantity: float | None = None
    regular_price: float | None = None
    bulk_price: float | None = None
    estimated_savings_pct: float = 0.0
    meets_bulk_threshold: bool
    existing_campaign_id: str | None = None
    rationale: str


class AIDemandAnalysisResponse(BaseModel):
    """Verified outcome from running AI Grocery Agent demand aggregation & recommendation tools."""

    analyzed_at: datetime
    total_open_requests: int
    total_historical_order_lines: int
    llm_mode: str
    summary: str
    recommendations: list[AIDemandRecommendation] = []
    created_campaign_ids: list[str] = []
