"""Security dashboard, delivery tracking, alerts, and daily visitor report schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.visitor import VisitorEntryLogResponse, VisitorResponse


class DeliveryType(str, Enum):
    """Supported delivery categories."""

    FOOD = "food"
    GROCERY = "grocery"
    COURIER = "courier"
    MEDICINE = "medicine"
    OTHER = "other"


class DeliveryStatus(str, Enum):
    """Lifecycle states for gate deliveries."""

    AT_GATE = "at_gate"
    NOTIFIED = "notified"
    COLLECTED = "collected"
    RETURNED = "returned"


class DeliveryCreate(BaseModel):
    """Security/admin payload to log an incoming delivery."""

    model_config = ConfigDict(extra="forbid")

    apartment_id: UUID
    resident_name: str | None = Field(default=None, max_length=120)
    delivery_type: DeliveryType
    vendor_or_carrier: str = Field(..., min_length=2, max_length=100)
    courier_name: str = Field(..., min_length=2, max_length=100)
    courier_mobile: str | None = Field(default=None, max_length=30)
    tracking_reference: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=300)


class DeliveryStatusUpdate(BaseModel):
    """Update delivery collection status."""

    model_config = ConfigDict(extra="forbid")

    status: DeliveryStatus


class DeliveryResponse(BaseModel):
    """Persisted gate delivery record."""

    id: str
    apartment_id: str
    apartment_label: str | None = None
    resident_name: str | None = None
    delivery_type: DeliveryType
    vendor_or_carrier: str
    courier_name: str
    courier_mobile: str | None = None
    tracking_reference: str | None = None
    notes: str | None = None
    status: DeliveryStatus
    recorded_by: str
    received_at: datetime
    collected_at: datetime | None = None


class AlertType(str, Enum):
    """Security incident / alert types."""

    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    EMERGENCY = "emergency"
    UNAUTHORIZED_ENTRY = "unauthorized_entry"
    FIRE_SAFETY = "fire_safety"
    OTHER = "other"


class AlertSeverity(str, Enum):
    """Alert severity levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    """Incident lifecycle status."""

    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class SecurityAlertCreate(BaseModel):
    """Payload to report a suspicious activity or emergency alert."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=160)
    description: str = Field(..., min_length=5, max_length=1500)
    alert_type: AlertType = AlertType.SUSPICIOUS_ACTIVITY
    severity: AlertSeverity = AlertSeverity.HIGH
    location: str = Field(..., min_length=2, max_length=160)


class SecurityAlertStatusUpdate(BaseModel):
    """Payload to acknowledge or resolve a security alert."""

    model_config = ConfigDict(extra="forbid")

    status: AlertStatus


class SecurityAlertResponse(BaseModel):
    """Persisted security incident alert."""

    id: str
    title: str
    description: str
    alert_type: AlertType
    severity: AlertSeverity
    location: str
    status: AlertStatus
    reported_by: str
    resolved_by: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None


class SecurityDashboardSummary(BaseModel):
    """Live KPI summary for apartment security personnel and administrators."""

    total_visitors_today: int
    currently_inside_visitors: int
    expected_visitors: int
    pending_visitor_approvals: int
    delivery_entries_today: int
    active_deliveries_at_gate: int
    open_security_alerts: int
    recent_gate_activities: list[VisitorEntryLogResponse] = []


class DailyVisitorReportResponse(BaseModel):
    """Authorized daily visitor summary and records report."""

    report_date: str
    total_visitors: int
    checked_in_count: int
    checked_out_count: int
    pending_count: int
    approved_count: int
    rejected_count: int
    by_category: dict[str, int] = {}
    visitors: list[VisitorResponse] = []
