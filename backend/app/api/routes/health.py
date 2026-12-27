"""Health check endpoint."""

from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def health_check(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    """Return service liveness and configuration status without leaking secrets."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        supabase_configured=settings.supabase_configured,
        supabase_host=settings.supabase_host,
        timestamp=datetime.now(timezone.utc),
    )
