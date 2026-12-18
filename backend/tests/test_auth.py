"""Authentication and role resolution tests."""

from fastapi.testclient import TestClient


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
