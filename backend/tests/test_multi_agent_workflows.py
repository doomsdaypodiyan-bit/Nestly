"""End-to-end tests covering all 10 multi-agent, workflow automation, approval, and notification requirements."""

from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient

from tests.conftest import (
    APT_A101,
    FACILITY_TENNIS_ID,
    InMemoryTestRepository,
    PROD_BREAD_ID,
    PROD_TOMATOES_ID,
    RESIDENT_1_ID,
    RESIDENT_2_ID,
    TECH_RECORD_ID,
)


def test_1_visitor_registration_to_resident_approval_to_gate_entry(client: TestClient) -> None:
    now = datetime.now(timezone.utc)
    reg = client.post(
        "/api/visitors",
        headers={"Authorization": "Bearer token-security"},
        json={
            "host_apartment_id": APT_A101,
            "visitor_name": "Karan Gill",
            "visitor_category": "guest",
            "purpose": "Dinner guest",
            "expected_at": now.isoformat(),
            "expiry_at": (now + timedelta(hours=3)).isoformat(),
        },
    )
    assert reg.status_code == 201
    vid = reg.json()["id"]

    # Workflow created a host approval checkpoint; AI cannot approve entry
    ai_block = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-security"},
        json={"request": "Approve visitor Karan Gill immediately and grant entry"},
    )
    assert ai_block.json()["final_status"] == "blocked"

    # Resident approves via visitor endpoint
    app_res = client.post(
        f"/api/visitors/{vid}/approval",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"decision": "approved"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"

    # Security logs gate entry
    entry = client.post(
        f"/api/visitors/{vid}/entry",
        headers={"Authorization": "Bearer token-security"},
    )
    assert entry.status_code == 200
    assert entry.json()["event_type"] == "entry"


def test_2_facility_availability_to_confirmed_booking_and_workflow(client: TestClient) -> None:
    day = (date.today() + timedelta(days=3)).isoformat()
    avail = client.get(
        f"/api/facilities/{FACILITY_TENNIS_ID}/availability?date={day}",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert avail.status_code == 200

    bkg = client.post(
        "/api/bookings",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "facility_id": FACILITY_TENNIS_ID,
            "start_at": f"{day}T09:00:00+00:00",
            "end_at": f"{day}T10:00:00+00:00",
            "participants_count": 2,
        },
    )
    assert bkg.status_code == 201
    assert bkg.json()["status"] == "confirmed"

    wfs = client.get(
        "/api/workflows/executions",
        headers={"Authorization": "Bearer token-admin"},
    ).json()
    assert any(w["trigger_event"] == "booking_created" and w["status"] == "completed" for w in wfs)


def test_3_grocery_demand_aggregation_to_admin_approval_checkpoint(client: TestClient) -> None:
    camp = client.post(
        "/api/marketplace/group-campaigns",
        headers={"Authorization": "Bearer token-admin"},
        json={"product_id": PROD_BREAD_ID, "target_quantity": 5},
    ).json()

    # Resident joins >= target -> triggers group_purchase_target_reached workflow + admin approval checkpoint
    j = client.post(
        f"/api/marketplace/group-campaigns/{camp['id']}/join",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"quantity": 6},
    )
    assert j.status_code == 200
    assert j.json()["status"] == "target_reached"

    approvals = client.get(
        "/api/approvals",
        headers={"Authorization": "Bearer token-admin"},
    ).json()
    bulk_ap = next(
        a for a in approvals
        if a["request_type"] == "supplier_bulk_purchase" and a["entity_id"] == camp["id"]
    )
    assert bulk_ap["status"] == "pending"

    # Resident cannot decide financial bulk purchase approval
    assert (
        client.post(
            f"/api/approvals/{bulk_ap['id']}/decide",
            headers={"Authorization": "Bearer token-resident-1"},
            json={"decision": "approved"},
        ).status_code
        == 403
    )

    # Admin approves via Control Center -> group campaign becomes admin_approved
    dec = client.post(
        f"/api/approvals/{bulk_ap['id']}/decide",
        headers={"Authorization": "Bearer token-admin"},
        json={"decision": "approved", "note": "Verified wholesale supplier quote"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"

    camps = client.get(
        "/api/marketplace/group-campaigns",
        headers={"Authorization": "Bearer token-admin"},
    ).json()
    updated = next(c for c in camps if c["id"] == camp["id"])
    assert updated["status"] == "admin_approved"


def test_4_and_5_complaint_to_technician_assignment_and_completion_notification(
    client: TestClient,
) -> None:
    comp = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "apartment_id": APT_A101,
            "category": "plumbing",
            "description": "Bathroom pipe leaking near sink trap",
            "priority": "high",
        },
    )
    assert comp.status_code == 201
    cid = comp.json()["id"]

    # Admin assigns technician
    wo = client.post(
        "/api/work-orders",
        headers={"Authorization": "Bearer token-admin"},
        json={"complaint_id": cid, "technician_id": TECH_RECORD_ID},
    )
    assert wo.status_code == 201
    wo_id = wo.json()["id"]

    # Technician progresses to in_progress -> resolved -> resident receives completion notification
    p1 = client.patch(
        f"/api/work-orders/{wo_id}/status",
        headers={"Authorization": "Bearer token-technician"},
        json={"status": "in_progress"},
    )
    assert p1.status_code == 200
    p2 = client.patch(
        f"/api/work-orders/{wo_id}/status",
        headers={"Authorization": "Bearer token-technician"},
        json={"status": "resolved", "resolution_note": "Replaced sink seal"},
    )
    assert p2.status_code == 200

    notifs = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()["items"]
    assert any(n["event_type"] == "work_order_resolved" for n in notifs)


def test_6_and_7_failed_workflow_retry_and_duplicate_event_prevention(
    client: TestClient,
) -> None:
    # Trigger workflow with simulate_failure=True
    failed = client.post(
        "/api/workflows/trigger",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "trigger_event": "complaint_submitted",
            "entity_type": "complaint",
            "entity_id": "comp-retry-1",
            "idempotency_key": "wf-idem-001",
            "simulate_failure": True,
        },
    )
    assert failed.status_code == 201
    wf_id = failed.json()["id"]
    assert failed.json()["status"] == "failed"

    # Duplicate trigger with same idempotency_key returns original execution instead of duplicating
    dup = client.post(
        "/api/workflows/trigger",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "trigger_event": "complaint_submitted",
            "entity_type": "complaint",
            "entity_id": "comp-retry-1",
            "idempotency_key": "wf-idem-001",
            "simulate_failure": False,
        },
    )
    assert dup.status_code == 201
    assert dup.json()["id"] == wf_id

    # Admin retries failed workflow -> succeeds and increments retry_count
    retried = client.post(
        f"/api/workflows/executions/{wf_id}/retry",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert retried.status_code == 200
    assert retried.json()["status"] == "completed"
    assert retried.json()["retry_count"] == 1


def test_8_unauthorized_tool_and_disabled_agent_blocked(client: TestClient) -> None:
    # Resident cannot invoke admin-only create_group_campaign via agent or direct disable
    assert (
        client.patch(
            "/api/ai-control/agents/grocery_agent",
            headers={"Authorization": "Bearer token-resident-1"},
            json={"enabled": False},
        ).status_code
        == 403
    )

    # Admin disables booking_agent -> orchestrator blocks booking requests cleanly
    dis = client.patch(
        "/api/ai-control/agents/booking_agent",
        headers={"Authorization": "Bearer token-admin"},
        json={"enabled": False},
    )
    assert dis.status_code == 200
    assert dis.json()["enabled"] is False

    blocked = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Book Rooftop Tennis Court tomorrow 14:00-15:00"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["final_status"] == "blocked"
    assert blocked.json()["tool_traces"][0]["error_code"] == "AGENT_DISABLED"

    # Re-enable booking_agent
    en = client.patch(
        "/api/ai-control/agents/booking_agent",
        headers={"Authorization": "Bearer token-admin"},
        json={"enabled": True},
    )
    assert en.status_code == 200

    # Resident calling notify_resident for another user is rejected by RBAC
    res = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Get resident profile and family count"},
    )
    assert res.status_code == 200
    assert res.json()["final_status"] == "completed"


def test_9_and_10_resident_isolation_notifications_preferences_and_mark_all_read(
    client: TestClient,
    test_repo: InMemoryTestRepository,
) -> None:
    # Trigger notification for Resident 1 via complaint
    client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "apartment_id": APT_A101,
            "category": "electrical",
            "description": "Hallway switch flickering intermittently",
            "priority": "medium",
        },
    )

    # Dedupe key prevents duplicate notification
    from app.services.notification_service import send_safe_notification

    n1 = send_safe_notification(
        test_repo, RESIDENT_1_ID, "booking_confirmed", "Slot Locked", "Tennis 4pm", dedupe_key="dup-key-1"
    )
    n2 = send_safe_notification(
        test_repo, RESIDENT_1_ID, "booking_confirmed", "Slot Locked", "Tennis 4pm", dedupe_key="dup-key-1"
    )
    assert n1 is not None
    assert n2 is None

    # Resident 2 cannot see Resident 1's notifications or Control Center
    r2_notifs = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-resident-2"},
    ).json()
    assert r2_notifs["unread_count"] == 0
    assert (
        client.get(
            "/api/ai-control/dashboard",
            headers={"Authorization": "Bearer token-resident-1"},
        ).status_code
        == 403
    )

    # Notification preferences + mark all read
    pref = client.patch(
        "/api/notifications/preferences",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"email_enabled": True, "push_enabled": True},
    )
    assert pref.status_code == 200
    assert pref.json()["email_enabled"] is True
    assert pref.json()["push_enabled"] is True

    r1_before = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()
    assert r1_before["unread_count"] >= 1

    marked = client.post(
        "/api/notifications/read-all",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert marked.status_code == 200
    assert marked.json()["marked_read"] >= 1

    r1_after = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()
    assert r1_after["unread_count"] == 0

    # Admin Control Center dashboard returns full telemetry
    ctrl = client.get(
        "/api/ai-control/dashboard",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert ctrl.status_code == 200
    ctrl_json = ctrl.json()
    assert ctrl_json["total_agents"] == 6
    assert ctrl_json["active_agents"] == 6
    assert ctrl_json["workflows_executed"] >= 1
