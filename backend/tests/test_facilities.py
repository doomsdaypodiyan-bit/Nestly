"""Facility availability, conflict prevention, and booking cancellation tests."""

from datetime import date, timedelta
from fastapi.testclient import TestClient

from tests.conftest import FACILITY_TENNIS_ID


def test_facility_booking_prevents_overlap_and_protects_cancellation(
    client: TestClient,
) -> None:
    target = (date.today() + timedelta(days=1)).isoformat()

    facs = client.get("/api/facilities", headers={"Authorization": "Bearer token-resident-1"})
    assert facs.status_code == 200
    assert len(facs.json()) == 1

    # Valid booking 10:00 - 11:00 UTC
    b1 = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": f"{target}T10:00:00Z",
            "end_at": f"{target}T11:00:00Z",
            "purpose": "Morning match",
        },
    )
    assert b1.status_code == 201
    booking_id = b1.json()["id"]

    # Overlapping booking 10:30 - 11:30 UTC is blocked with 409
    overlap = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-2"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": f"{target}T10:30:00Z",
            "end_at": f"{target}T11:30:00Z",
        },
    )
    assert overlap.status_code == 409
    assert overlap.json()["error_code"] == "BOOKING_CONFLICT"

    # Outside opening hours (21:00 close) is blocked with 422
    late = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-2"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": f"{target}T21:00:00Z",
            "end_at": f"{target}T22:00:00Z",
        },
    )
    assert late.status_code == 422
    assert late.json()["error_code"] == "OUTSIDE_OPENING_HOURS"

    # Resident 2 cannot cancel Resident 1's booking
    other_cancel = client.delete(
        f"/api/bookings/{booking_id}",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert other_cancel.status_code == 403

    # Resident 1 cancels own booking
    own_cancel = client.delete(
        f"/api/bookings/{booking_id}",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert own_cancel.status_code == 200
    assert own_cancel.json()["status"] == "cancelled"


def test_booking_confirmation_notifications_and_reminder(client: TestClient) -> None:
    target = (date.today() + timedelta(days=2)).isoformat()
    created = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": f"{target}T09:00:00Z",
            "end_at": f"{target}T10:00:00Z",
            "purpose": "Doubles practice",
        },
    ).json()

    notifs = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()
    channels = {n["channel"] for n in notifs["items"]}
    assert "in_app" in channels
    assert "email_sink" in channels

    # Resident 2 cannot trigger reminder for Resident 1's booking
    forbidden = client.post(
        f"/api/bookings/{created['id']}/reminder",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert forbidden.status_code == 403

    reminder = client.post(
        f"/api/bookings/{created['id']}/reminder",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert reminder.status_code == 200
    assert reminder.json()["status"] == "reminder_recorded"
    assert reminder.json()["channel"] == "email_sink"

    # Audit log is visible to admin and includes booking event
    audit = client.get("/api/audit-logs", headers={"Authorization": "Bearer token-admin"})
    assert audit.status_code == 200
    assert any(entry["action"] == "facility_booking_created" for entry in audit.json())
