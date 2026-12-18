"""Complaint vertical slice and cross-user authorization tests."""

from fastapi.testclient import TestClient

from tests.conftest import APT_A101, APT_B201, RESIDENT_1_ID, RESIDENT_2_ID


def test_resident_can_submit_and_list_own_complaint(client: TestClient) -> None:
    create_resp = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "plumbing",
            "description": "Bathroom sink faucet is leaking continuously.",
            "priority": "high",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["resident_id"] == RESIDENT_1_ID
    assert created["apartment_id"] == APT_A101
    assert created["status"] == "submitted"
    assert created["priority"] == "high"

    list_resp = client.get(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == created["id"]


def test_resident_cannot_spoof_resident_id_or_status(client: TestClient) -> None:
    response = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "electrical",
            "description": "Corridor light is flickering near unit 101.",
            "resident_id": RESIDENT_2_ID,
            "status": "resolved",
        },
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "VALIDATION_ERROR"


def test_resident_cannot_submit_complaint_for_another_apartment(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "hvac",
            "description": "AC vent making loud rattling noise.",
            "apartment_id": APT_B201,
        },
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "APARTMENT_ACCESS_DENIED"


def test_resident_cannot_access_another_residents_complaint_by_id(
    client: TestClient,
) -> None:
    # Resident 1 creates a complaint
    create_resp = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "elevator",
            "description": "Block A elevator door closes too fast.",
        },
    )
    assert create_resp.status_code == 201
    complaint_id = create_resp.json()["id"]

    # Resident 2 tries to fetch Resident 1's complaint directly by ID
    forbidden_resp = client.get(
        f"/api/complaints/{complaint_id}",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert forbidden_resp.status_code == 403
    assert forbidden_resp.json()["error_code"] == "COMPLAINT_ACCESS_DENIED"

    # Resident 2's list endpoint also excludes Resident 1's complaint
    list_resp = client.get(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 0


def test_admin_can_view_all_complaints_while_security_and_technician_are_blocked(
    client: TestClient,
) -> None:
    client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "cleaning",
            "description": "Lobby glass door needs cleaning after rain.",
        },
    )
    client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-2"},
        json={
            "category": "security",
            "description": "Side gate intercom button is unresponsive.",
        },
    )

    admin_resp = client.get(
        "/api/complaints",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["total"] == 2

    sec_resp = client.get(
        "/api/complaints",
        headers={"Authorization": "Bearer token-security"},
    )
    assert sec_resp.status_code == 403

    tech_resp = client.get(
        "/api/complaints",
        headers={"Authorization": "Bearer token-technician"},
    )
    assert tech_resp.status_code == 403


def test_short_description_fails_validation(client: TestClient) -> None:
    response = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "other",
            "description": "broken",
        },
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "VALIDATION_ERROR"
