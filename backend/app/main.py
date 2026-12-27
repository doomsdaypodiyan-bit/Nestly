"""FastAPI application entrypoint for Nestly."""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    agents,
    ai_control,
    auth,
    complaints,
    facilities,
    grocery,
    grocery_marketplace,
    health,
    maintenance,
    notifications,
    resident,
    security,
    visitors,
)
from app.core.config import get_settings
from app.core.security import ApiError


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Nestly — Intelligent Multi-Agent Platform for Smart Residential "
            "Community Management (Sprint 1 Foundation API)."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    cors_regex = settings.cors_origin_regex.strip() or (
        r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
        if settings.environment == "development"
        else None
    )

    @app.middleware("http")
    async def error_safety_middleware(request: Request, call_next):
        """Convert domain and unhandled exceptions inside CORSMiddleware so browsers never see CORS-stripped 500/503s."""
        try:
            return await call_next(request)
        except ApiError as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail, "error_code": exc.error_code},
            )
        except HTTPException as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": str(exc.detail), "error_code": "HTTP_ERROR"},
            )
        except Exception as exc:
            msg = str(exc)
            if (
                "PGRST205" in msg
                or "42703" in msg
                or "Could not find the table" in msg
                or "does not exist" in msg
            ):
                return JSONResponse(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    content={
                        "detail": "Database schema is incomplete. Run supabase/setup.sql in Supabase SQL Editor.",
                        "error_code": "DATABASE_MIGRATION_REQUIRED",
                    },
                )
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "detail": "An unexpected server error occurred.",
                    "error_code": "INTERNAL_ERROR",
                },
            )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=cors_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ApiError)
    async def api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "error_code": exc.error_code},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        _request: Request, exc: HTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": str(exc.detail), "error_code": "HTTP_ERROR"},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first.get("loc", []))
        msg = first.get("msg", "Invalid request payload.")
        detail = f"{loc}: {msg}" if loc else msg
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": detail, "error_code": "VALIDATION_ERROR"},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        msg = str(exc)
        if (
            "PGRST205" in msg
            or "42703" in msg
            or "Could not find the table" in msg
            or "does not exist" in msg
        ):
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "detail": "Database schema is incomplete. Run supabase/setup.sql in Supabase SQL Editor.",
                    "error_code": "DATABASE_MIGRATION_REQUIRED",
                },
            )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "An unexpected server error occurred.",
                "error_code": "INTERNAL_ERROR",
            },
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(complaints.router)
    app.include_router(maintenance.router)
    app.include_router(visitors.router)
    app.include_router(grocery.router)
    app.include_router(grocery_marketplace.router)
    app.include_router(facilities.router)
    app.include_router(notifications.router)
    app.include_router(agents.router)
    app.include_router(ai_control.router)
    app.include_router(resident.router)
    app.include_router(security.router)

    return app


app = create_app()
