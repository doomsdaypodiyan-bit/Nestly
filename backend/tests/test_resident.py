"""Resident management portal tests: profile, family members, dashboard, activity, and community info."""

from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient

from tests.conftest import FACILITY_TENNIS_ID


def test_resident_profile_photo_floor_and_family_member_isolation(
    client: TestClient,
) -> None:
    me = client.get("/api/me", headers={"Authorization": "Bearer token-resident-1"}).json()
    assert me["apartments"][0]["floor_number"] == 1

    # Resident updates display name, phone, and profile photo URL
    updated = client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "display_name": "Aarav Mehta Updated",
            "phone": "+1-555-7777",
            "avatar_url": "https://example.com/avatar.png",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["avatar_url"] == "https://example.com/avatar.png"

    # Resident 1 adds a family member
    added = client.post(
        "/api/resident/family-members",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "full_name": "Ananya Mehta",
            "relationship": "spouse",
            "age": 31,
            "phone": "+1-555-0142",
        },
    )
    assert added.status_code == 201
    member_id = added.json()["id"]

    # Resident 2 cannot see or delete Resident 1's family member
    res2_list = client.get(
        "/api/resident/family-members",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert res2_list.status_code == 200
    assert res2_list.json() == []

    res2_del = client.delete(
        f"/api/resident/family-members/{member_id}",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert res2_del.status_code == 404

    # Resident 1 removes own family member
    res1_del = client.delete(
        f"/api/resident/family-members/{member_id}",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert res1_del.status_code == 200


def test_dynamic_resident_dashboard_activity_and_complaint_images(
    client: TestClient,
) -> None:
    target = (date.today() + timedelta(days=1)).isoformat()

    # Add family member, complaint with image attachment, grocery request, and booking
    client.post(
        "/api/resident/family-members",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"full_name": "Reya Mehta", "relationship": "child", "age": 7},
    )
    comp = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "plumbing",
            "description": "Leaking kitchen pipe under the sink.",
            "priority": "high",
            "image_urls": ["https://example.com/leak-photo.jpg"],
        },
    )
    assert comp.status_code == 201
    assert comp.json()["image_urls"] == ["https://example.com/leak-photo.jpg"]

    # Invalid attachment scheme is rejected
    bad_img = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "other",
            "description": "Invalid attachment scheme test.",
            "image_urls": ["javascript:alert(1)"],
        },
    )
    assert bad_img.status_code == 422

    client.post(
        "/api/grocery-requests",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "product": "Organic Tomatoes",
            "quantity": 2,
            "unit": "kg",
            "requested_for": (date.today() + timedelta(days=2)).isoformat(),
        },
    )
    client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": f"{target}T10:00:00Z",
            "end_at": f"{target}T11:00:00Z",
            "purpose": "Singles match",
        },
    )

    # Admin publishes notice, event, and contact (resident blocked from publishing)
    res_pub = client.post(
        "/api/community/notices",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"title": "Unauthorized", "content": "Should fail"},
    )
    assert res_pub.status_code == 403

    client.post(
        "/api/community/notices",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "title": "Water Tank Maintenance",
            "content": "Scheduled cleaning Saturday morning.",
            "category": "maintenance",
            "pinned": True,
        },
    )
    client.post(
        "/api/community/events",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "title": "Community Townhall",
            "description": "Quarterly community review.",
            "location": "Clubhouse Hall",
            "event_date": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        },
    )
    client.post(
        "/api/community/contacts",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "name": "Gate Security",
            "role_title": "24/7 Control Desk",
            "department": "Security",
            "phone": "+1-555-0199",
            "is_emergency": True,
        },
    )

    # Verify dynamic dashboard counts for Resident 1
    dash = client.get(
        "/api/resident/dashboard",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_family_members"] == 1
    assert d["pending_maintenance_complaints"] == 1
    assert d["active_service_requests"] == 2
    assert d["upcoming_bookings"] == 1
    assert len(d["recent_announcements"]) == 1
    assert d["next_booking"]["facility_name"] == "Rooftop Tennis Court"

    # Resident 2's dashboard stays completely isolated
    dash2 = client.get(
        "/api/resident/dashboard",
        headers={"Authorization": "Bearer token-resident-2"},
    ).json()
    assert dash2["total_family_members"] == 0
    assert dash2["pending_maintenance_complaints"] == 0
    assert dash2["upcoming_bookings"] == 0

    # Activity feed includes Resident 1's complaint, booking, grocery request & group order
    act = client.get(
        "/api/resident/activity",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert act.status_code == 200
    types = {item["activity_type"] for item in act.json()}
    assert {"maintenance", "booking", "grocery_request", "group_order"}.issubset(types)

    info = client.get(
        "/api/community/info",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert info.status_code == 200
    assert len(info.json()["notices"]) == 1
    assert len(info.json()["events"]) == 1
    assert len(info.json()["contacts"]) == 1
