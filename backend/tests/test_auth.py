"""Authentication and role resolution tests."""

from types import SimpleNamespace
from fastapi.testclient import TestClient

from app.core.security import _extract_profile_metadata


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/me")
    assert response.status_code == 401
    assert response.json()["error_code"] == "AUTH_REQUIRED"


def test_me_rejects_invalid_token(client: TestClient) -> None:
    response = client.get(
        "/api/me",
        headers={"Authorization": "Bearer forged-token"},
    )
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_TOKEN"


def test_me_returns_server_validated_role_ignoring_client_headers(
    client: TestClient,
) -> None:
    response = client.get(
        "/api/me",
        headers={
            "Authorization": "Bearer token-resident-1",
            "X-User-Role": "admin",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "resident"
    assert data["display_name"] == "Aarav Mehta"
    assert len(data["apartments"]) == 1
    assert data["apartments"][0]["unit_number"] == "101"


def test_profile_alias_returns_admin_role(client: TestClient) -> None:
    response = client.get(
        "/api/profile",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_profile_update_allows_display_name_and_blocks_role_field(
    client: TestClient,
) -> None:
    bad = client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"role": "admin"},
    )
    assert bad.status_code == 422

    ok = client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"display_name": "Aarav M.", "phone": "+1-555-9999"},
    )
    assert ok.status_code == 200
    assert ok.json()["display_name"] == "Aarav M."
    assert ok.json()["role"] == "resident"


def test_google_new_user_provisions_resident_profile_only(
    client: TestClient,
) -> None:
    first = client.get(
        "/api/me",
        headers={
            "Authorization": "Bearer token-google-new",
            "X-User-Role": "admin",
        },
    )
    assert first.status_code == 200
    payload = first.json()
    assert payload["role"] == "resident"
    assert payload["email"] == "new.google.user@gmail.com"
    assert payload["display_name"] == "Riya Sharma"
    assert payload["avatar_url"] == "https://lh3.googleusercontent.com/a/example-avatar"

    # Subsequent calls retrieve the same profile idempotently
    second = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-new"},
    )
    assert second.status_code == 200
    assert second.json()["id"] == payload["id"]
    assert second.json()["role"] == "resident"


def test_google_linked_existing_admin_preserves_role_and_profile(
    client: TestClient,
) -> None:
    response = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-linked-admin"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "admin"
    assert data["display_name"] == "Priya Nair"


def test_extract_profile_metadata_reads_google_claims_without_role() -> None:
    fake_user = SimpleNamespace(
        user_metadata={
            "full_name": "Google User",
            "picture": "https://example.com/photo.png",
            "role": "admin",
        }
    )
    display_name, avatar_url = _extract_profile_metadata(fake_user)
    assert display_name == "Google User"
    assert avatar_url == "https://example.com/photo.png"
