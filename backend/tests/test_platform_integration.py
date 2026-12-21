"""Platform-wide end-to-end integration test across Resident, Security, Booking, and Grocery portals."""

from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient

from tests.conftest import APT_A101, FACILITY_TENNIS_ID, PROD_BREAD_ID, PROD_TOMATOES_ID


def test_cross_portal_resident_security_booking_grocery_integration(
    client: TestClient,
) -> None:
    # 1. Auth & Resident Portal: /me + profile + family member + maintenance complaint
    me = client.get("/api/me", headers={"Authorization": "Bearer token-resident-1"})
    assert me.status_code == 200
    assert me.json()["role"] == "resident"

    prof = client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"display_name": "Aarav Mehta", "phone": "+1-555-0101"},
    )
    assert prof.status_code == 200

    fam = client.post(
        "/api/resident/family-members",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"full_name": "Ananya Mehta", "relationship": "spouse", "age": 32},
    )
    assert fam.status_code == 201

    comp = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "apartment_id": APT_A101,
            "category": "plumbing",
            "description": "Bathroom sink faucet leaking overnight",
            "priority": "high",
        },
    )
    assert comp.status_code == 201

    # 2. Security Portal: visitor approval -> gate entry + delivery tracking + incident alert
    now = datetime.now(timezone.utc)
    vis = client.post(
        "/api/visitors",
        headers={"Authorization": "Bearer token-security"},
        json={
            "host_apartment_id": APT_A101,
            "visitor_name": "Rohan Kapoor",
            "mobile_number": "+1-555-0190",
            "visitor_category": "guest",
            "resident_name": "Aarav Mehta",
            "purpose": "Family dinner",
            "expected_at": now.isoformat(),
            "expiry_at": (now + timedelta(hours=5)).isoformat(),
        },
    )
    assert vis.status_code == 201
    visitor_id = vis.json()["id"]

    vis_approve = client.post(
        f"/api/visitors/{visitor_id}/approval",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"decision": "approved"},
    )
    assert vis_approve.status_code == 200

    vis_entry = client.post(
        f"/api/visitors/{visitor_id}/entry",
        headers={"Authorization": "Bearer token-security"},
    )
    assert vis_entry.status_code == 200
    assert vis_entry.json()["event_type"] == "entry"

    dlv = client.post(
        "/api/security/deliveries",
        headers={"Authorization": "Bearer token-security"},
        json={
            "apartment_id": APT_A101,
            "resident_name": "Aarav Mehta",
            "delivery_type": "courier",
            "vendor_or_carrier": "BlueDart Express",
            "courier_name": "Suresh",
        },
    )
    assert dlv.status_code == 201

    # 3. Booking Portal: check availability & book tennis slot; verify overlap conflict
    target_day = (date.today() + timedelta(days=2)).isoformat()
    avail = client.get(
        f"/api/facilities/{FACILITY_TENNIS_ID}/availability?date={target_day}",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert avail.status_code == 200

    start_iso = f"{target_day}T10:00:00+00:00"
    end_iso = f"{target_day}T11:00:00+00:00"
    bkg = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": start_iso,
            "end_at": end_iso,
            "participants_count": 2,
            "purpose": "Morning doubles match",
        },
    )
    assert bkg.status_code == 201
    assert bkg.json()["status"] == "confirmed"

    overlap = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-2"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": start_iso,
            "end_at": end_iso,
            "participants_count": 2,
        },
    )
    assert overlap.status_code == 409

    # 4. Grocery Marketplace Portal: cart order + join admin-launched group campaign
    cart_add = client.post(
        "/api/marketplace/cart/items",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"product_id": PROD_TOMATOES_ID, "quantity": 3},
    )
    assert cart_add.status_code == 200

    order = client.post(
        "/api/marketplace/orders",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"fulfillment_type": "delivery"},
    )
    assert order.status_code == 201

    camp = client.post(
        "/api/marketplace/group-campaigns",
        headers={"Authorization": "Bearer token-admin"},
        json={"product_id": PROD_BREAD_ID, "target_quantity": 6},
    )
    assert camp.status_code == 201
    joined = client.post(
        f"/api/marketplace/group-campaigns/{camp.json()['id']}/join",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"quantity": 2},
    )
    assert joined.status_code == 200

    # 5. Cross-Portal Synchronization: Dashboard KPIs & Unified Resident Activity
    dash = client.get(
        "/api/resident/dashboard",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_family_members"] == 1
    assert d["pending_maintenance_complaints"] == 1
    assert d["upcoming_bookings"] == 1
    assert d["active_service_requests"] == 2  # 1 open complaint + 1 placed grocery order
    assert d["unread_notifications"] >= 2

    act = client.get(
        "/api/resident/activity",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert act.status_code == 200
    types = {item["activity_type"] for item in act.json()}
    assert {
        "maintenance",
        "booking",
        "visitor",
        "delivery",
        "grocery_order",
        "group_campaign",
    }.issubset(types)

    # 6. Cross-Portal RBAC Guardrails
    assert (
        client.get(
            "/api/security/alerts",
            headers={"Authorization": "Bearer token-resident-1"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/marketplace/cart",
            headers={"Authorization": "Bearer token-security"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/complaints",
            headers={"Authorization": "Bearer token-security"},
        ).status_code
        == 403
    )
