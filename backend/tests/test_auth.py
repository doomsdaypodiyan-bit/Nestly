"""Authentication and role resolution tests."""

from types import SimpleNamespace
from fastapi.testclient import TestClient

from app.core.security import _extract_profile_metadata
from tests.conftest import APT_A101, APT_A103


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


def test_new_google_resident_can_link_unassigned_apartment_and_submit_complaint(
    client: TestClient,
) -> None:
    me_res = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-new"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["apartments"] == []

    avail_res = client.get(
        "/api/apartments/available",
        headers={"Authorization": "Bearer token-google-new"},
    )
    assert avail_res.status_code == 200
    avail_ids = [item["id"] for item in avail_res.json()]
    assert avail_ids == [APT_A103]

    # Cannot claim an apartment already occupied by another resident
    hijack = client.post(
        "/api/apartments/link",
        headers={"Authorization": "Bearer token-google-new"},
        json={"apartment_id": APT_A101, "relationship": "owner"},
    )
    assert hijack.status_code == 409
    assert hijack.json()["error_code"] == "APARTMENT_ALREADY_OCCUPIED"

    # Can claim an unassigned vacant apartment
    linked = client.post(
        "/api/apartments/link",
        headers={"Authorization": "Bearer token-google-new"},
        json={"apartment_id": APT_A103, "relationship": "tenant"},
    )
    assert linked.status_code == 200
    assert len(linked.json()["apartments"]) == 1
    assert linked.json()["apartments"][0]["id"] == APT_A103
    assert linked.json()["apartments"][0]["relationship"] == "tenant"

    # Cannot self-link a second apartment
    second = client.post(
        "/api/apartments/link",
        headers={"Authorization": "Bearer token-google-new"},
        json={"apartment_id": APT_A103, "relationship": "owner"},
    )
    assert second.status_code == 409
    assert second.json()["error_code"] == "APARTMENT_ALREADY_LINKED"

    # Can now submit a maintenance complaint for the newly linked unit
    complaint = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-google-new"},
        json={
            "category": "plumbing",
            "priority": "medium",
            "apartment_id": APT_A103,
            "description": "Bathroom faucet leaks continuously when closed.",
        },
    )
    assert complaint.status_code == 201
    assert complaint.json()["apartment_id"] == APT_A103


def test_admin_can_assign_occupied_apartment_to_another_resident(
    client: TestClient,
) -> None:
    me_res = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-new"},
    )
    new_user_id = me_res.json()["id"]

    forbidden = client.post(
        "/api/apartments/assign",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"resident_id": new_user_id, "apartment_id": APT_A101, "relationship": "family"},
    )
    assert forbidden.status_code == 403

    res_forbidden = client.get(
        "/api/residents",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert res_forbidden.status_code == 403

    res_list = client.get(
        "/api/residents",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert res_list.status_code == 200
    assert any(r["id"] == new_user_id for r in res_list.json())

    assigned = client.post(
        "/api/apartments/assign",
        headers={"Authorization": "Bearer token-admin"},
        json={"resident_id": new_user_id, "apartment_id": APT_A101, "relationship": "family"},
    )
    assert assigned.status_code == 200
    assert any(apt["id"] == APT_A101 for apt in assigned.json()["apartments"])
