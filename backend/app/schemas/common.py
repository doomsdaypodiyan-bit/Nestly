"""Common API response schemas."""

from datetime import datetime
from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str
    version: str
    environment: str
    supabase_configured: bool
    supabase_host: str | None = None
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Consistent error response payload."""

    detail: str
    error_code: str
