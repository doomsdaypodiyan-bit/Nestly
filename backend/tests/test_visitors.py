"""Visitor registration, resident approval, and security gate tests."""

from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from tests.conftest import APT_A101


def test_visitor_approval_required_before_security_gate_entry(client: TestClient) -> None:
    now = datetime.now(timezone.utc)
    reg = client.post(
        "/api/visitors",
        headers={"Authorization": "Bearer token-security"},
        json={
            "host_apartment_id": APT_A101,
            "visitor_name": "Rohan Kapoor",
            "purpose": "Appliance repair",
            "expected_at": (now + timedelta(minutes=10)).isoformat(),
            "expiry_at": (now + timedelta(hours=3)).isoformat(),
        },
    )
    assert reg.status_code == 201
    visitor_id = reg.json()["id"]
    assert reg.json()["status"] == "pending"

    # Security cannot log entry while pending
    pending_entry = client.post(
        f"/api/visitors/{visitor_id}/entry",
        headers={"Authorization": "Bearer token-security"},
    )
    assert pending_entry.status_code == 403
    assert pending_entry.json()["error_code"] == "VISITOR_NOT_AUTHORIZED"

    # Security cannot approve on behalf of resident
    sec_approve = client.post(
        f"/api/visitors/{visitor_id}/approval",
        headers={"Authorization": "Bearer token-security"},
        json={"decision": "approved"},
    )
    assert sec_approve.status_code == 403

    # Resident 2 (wrong apartment) cannot approve Resident 1's visitor
    other_res = client.post(
        f"/api/visitors/{visitor_id}/approval",
        headers={"Authorization": "Bearer token-resident-2"},
        json={"decision": "approved"},
    )
    assert other_res.status_code == 403

    # Host resident 1 approves
    approved = client.post(
        f"/api/visitors/{visitor_id}/approval",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"decision": "approved"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    # Resident cannot log gate entry (security only)
    res_entry = client.post(
        f"/api/visitors/{visitor_id}/entry",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert res_entry.status_code == 403

    # Security logs entry and exit
    entry = client.post(
        f"/api/visitors/{visitor_id}/entry",
        headers={"Authorization": "Bearer token-security"},
    )
    assert entry.status_code == 200
    assert entry.json()["event_type"] == "entry"

    exit_resp = client.post(
        f"/api/visitors/{visitor_id}/exit",
        headers={"Authorization": "Bearer token-security"},
    )
    assert exit_resp.status_code == 200
    assert exit_resp.json()["event_type"] == "exit"

    # Resident notifications recorded visitor request + entry/exit events
    notifs = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert notifs.status_code == 200
    assert notifs.json()["unread_count"] >= 2


def test_rejected_visitor_is_blocked_from_gate_entry(client: TestClient) -> None:
    now = datetime.now(timezone.utc)
    reg = client.post(
        "/api/visitors",
        headers={"Authorization": "Bearer token-security"},
        json={
            "host_apartment_id": APT_A101,
            "visitor_name": "Uninvited Guest",
            "purpose": "Sales",
            "expected_at": (now + timedelta(minutes=5)).isoformat(),
            "expiry_at": (now + timedelta(hours=2)).isoformat(),
        },
    ).json()

    rej = client.post(
        f"/api/visitors/{reg['id']}/approval",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"decision": "rejected"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    blocked_entry = client.post(
        f"/api/visitors/{reg['id']}/entry",
        headers={"Authorization": "Bearer token-security"},
    )
    assert blocked_entry.status_code == 403
    assert blocked_entry.json()["error_code"] == "VISITOR_NOT_AUTHORIZED"
