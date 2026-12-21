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


def test_admin_facility_management_slots_blocked_dates_and_approval_flow(
    client: TestClient,
) -> None:
    target = (date.today() + timedelta(days=2)).isoformat()
    blocked_day = (date.today() + timedelta(days=4)).isoformat()

    # Resident cannot create a facility
    res_create = client.post(
        "/api/facilities",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"name": "Sky Lounge", "capacity": 10},
    )
    assert res_create.status_code == 403

    # Admin creates an approval-required facility with a charge & blocked date
    hall_resp = client.post(
        "/api/facilities",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "name": "Clubhouse Banquet Hall",
            "category": "hall",
            "location": "Clubhouse Ground Floor",
            "description": "Large banquet hall",
            "capacity": 20,
            "opening_hours": {"open": "08:00", "close": "20:00"},
            "booking_duration_minutes": 120,
            "booking_charge": 50.0,
            "requires_approval": True,
            "min_cancel_hours": 2,
            "blocked_dates": [blocked_day],
        },
    )
    assert hall_resp.status_code == 201
    hall_id = hall_resp.json()["id"]

    # Availability endpoint returns computed slots & weekly summary
    avail = client.get(
        f"/api/facilities/{hall_id}/availability?date={target}",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert avail.status_code == 200
    assert len(avail.json()["time_slots"]) == 6

    weekly = client.get(
        f"/api/facilities/{hall_id}/weekly-availability?start_date={target}",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert weekly.status_code == 200
    assert len(weekly.json()["days"]) == 7

    # Blocked date is rejected
    blocked_try = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": hall_id,
            "start_at": f"{blocked_day}T10:00:00Z",
            "end_at": f"{blocked_day}T12:00:00Z",
        },
    )
    assert blocked_try.status_code == 409
    assert blocked_try.json()["error_code"] == "DATE_BLOCKED"

    # Exceeding capacity is rejected
    over_cap = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": hall_id,
            "start_at": f"{target}T10:00:00Z",
            "end_at": f"{target}T12:00:00Z",
            "participants_count": 25,
        },
    )
    assert over_cap.status_code == 422
    assert over_cap.json()["error_code"] == "CAPACITY_EXCEEDED"

    # Valid booking enters pending_approval and prevents double booking on same slot
    created = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": hall_id,
            "start_at": f"{target}T10:00:00Z",
            "end_at": f"{target}T12:00:00Z",
            "participants_count": 12,
            "purpose": "Family dinner",
        },
    )
    assert created.status_code == 201
    b_data = created.json()
    assert b_data["status"] == "pending_approval"
    assert b_data["booking_reference"].startswith("BKG-")

    conflict = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-2"},
        json={
            "facility_id": hall_id,
            "start_at": f"{target}T10:00:00Z",
            "end_at": f"{target}T12:00:00Z",
        },
    )
    assert conflict.status_code == 409

    # Resident cannot approve own booking; Admin approves -> confirmed + resident notified
    assert (
        client.post(
            f"/api/bookings/{b_data['id']}/decision",
            headers={"Authorization": "Bearer token-resident-1"},
            json={"decision": "approved"},
        ).status_code
        == 403
    )

    approved = client.post(
        f"/api/bookings/{b_data['id']}/decision",
        headers={"Authorization": "Bearer token-admin"},
        json={"decision": "approved", "note": "Deposit waived"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "confirmed"
    assert approved.json()["approval_note"] == "Deposit waived"
