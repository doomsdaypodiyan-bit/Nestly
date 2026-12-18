"""Maintenance work-order dispatch and status progression tests."""

from fastapi.testclient import TestClient

from tests.conftest import TECH_RECORD_ID


def test_admin_assigns_technician_and_technician_progresses_work_order(
    client: TestClient,
) -> None:
    comp = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category": "plumbing",
            "description": "Leaking shutoff valve behind washing machine.",
        },
    ).json()

    # Resident cannot assign technician
    res_assign = client.post(
        "/api/work-orders",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"complaint_id": comp["id"], "technician_id": TECH_RECORD_ID},
    )
    assert res_assign.status_code == 403

    # Admin assigns technician
    wo_resp = client.post(
        "/api/work-orders",
        headers={"Authorization": "Bearer token-admin"},
        json={"complaint_id": comp["id"], "technician_id": TECH_RECORD_ID},
    )
    assert wo_resp.status_code == 201
    wo = wo_resp.json()
    assert wo["status"] == "assigned"

    # Duplicate active assignment is rejected
    dup_resp = client.post(
        "/api/work-orders",
        headers={"Authorization": "Bearer token-admin"},
        json={"complaint_id": comp["id"], "technician_id": TECH_RECORD_ID},
    )
    assert dup_resp.status_code == 409

    # Technician cannot jump straight from assigned -> resolved
    bad_jump = client.patch(
        f"/api/work-orders/{wo['id']}/status",
        headers={"Authorization": "Bearer token-technician"},
        json={"status": "resolved"},
    )
    assert bad_jump.status_code == 409

    # Technician moves assigned -> in_progress -> resolved
    in_prog = client.patch(
        f"/api/work-orders/{wo['id']}/status",
        headers={"Authorization": "Bearer token-technician"},
        json={"status": "in_progress"},
    )
    assert in_prog.status_code == 200
    assert in_prog.json()["status"] == "in_progress"

    resolved = client.patch(
        f"/api/work-orders/{wo['id']}/status",
        headers={"Authorization": "Bearer token-technician"},
        json={"status": "resolved", "resolution_note": "Replaced valve washer."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolution_note"] == "Replaced valve washer."
