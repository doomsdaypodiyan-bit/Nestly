"""Health and deployment CORS tests."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "Nestly API"
    assert "supabase_configured" in body
    assert "timestamp" in body


def test_production_cors_origin_regex_allows_vercel_deployments(monkeypatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("CORS_ORIGIN_REGEX", r"^https://.*\.vercel\.app$")
    get_settings.cache_clear()
    try:
        prod_app = create_app()
        with TestClient(prod_app) as prod_client:
            preflight = prod_client.options(
                "/health",
                headers={
                    "Origin": "https://nestly-preview.vercel.app",
                    "Access-Control-Request-Method": "GET",
                },
            )
            assert preflight.status_code == 200
            assert (
                preflight.headers.get("access-control-allow-origin")
                == "https://nestly-preview.vercel.app"
            )
    finally:
        get_settings.cache_clear()


def test_settings_sanitizes_quoted_env_vars_and_exposes_supabase_host(monkeypatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", ' "https://example-ref.supabase.co/" ')
    monkeypatch.setenv("SUPABASE_ANON_KEY", " 'anon-key-value' ")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.supabase_url == "https://example-ref.supabase.co"
        assert settings.supabase_anon_key == "anon-key-value"
        assert settings.supabase_host == "example-ref.supabase.co"
        assert settings.supabase_configured is True
    finally:
        get_settings.cache_clear()
