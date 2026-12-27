"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"


def _clean_env_str(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) >= 2 and (
        (cleaned.startswith('"') and cleaned.endswith('"'))
        or (cleaned.startswith("'") and cleaned.endswith("'"))
    ):
        cleaned = cleaned[1:-1].strip()
    return cleaned


class Settings(BaseSettings):
    """Typed runtime settings for the Nestly FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Nestly API"
    app_version: str = "0.1.0"
    environment: str = "development"

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
    )
    cors_origin_regex: str = ""
    gemini_api_key: str = ""

    @field_validator(
        "environment",
        "supabase_url",
        "supabase_anon_key",
        "supabase_service_role_key",
        "cors_origins",
        "cors_origin_regex",
        "gemini_api_key",
        mode="before",
    )
    @classmethod
    def sanitize_env_strings(cls, value: object) -> object:
        if isinstance(value, str):
            return _clean_env_str(value)
        return value

    @field_validator("supabase_url", mode="after")
    @classmethod
    def normalize_supabase_url(cls, value: str) -> str:
        return value.rstrip("/")

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def supabase_host(self) -> str | None:
        """Return safe public hostname of configured Supabase project."""
        if not self.supabase_url:
            return None
        return urlparse(self.supabase_url).hostname

    @property
    def supabase_configured(self) -> bool:
        """Return True when minimum Supabase URL and anon key are present."""
        url = self.supabase_url.strip()
        anon = self.supabase_anon_key.strip()
        return bool(
            url
            and anon
            and "your-project-ref" not in url
            and "your-supabase-anon-key" not in anon
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
