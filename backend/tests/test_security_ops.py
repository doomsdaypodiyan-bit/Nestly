"""Security management workflows: visitor categories, duplicate prevention, deliveries, alerts, and daily reports."""

from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient

from tests.conftest import APT_A101, APT_B201


def test_visitor_metadata_duplicate_entry_guard_and_search(client: TestClient) -> None:
    now = datetime.now(timezone.utc)
    reg = client.post(
        "/api/visitors",
        headers={"Authorization": "Bearer token-security"},
        json={
            "host_apartment_id": APT_A101,
            "visitor_name": "Kiran Patel",
            "mobile_number": "+1-555-0190",
            "visitor_category": "service_provider",
            "resident_name": "Aarav Mehta",
            "purpose": "Fiber router installation",
            "vehicle_number": "ka-01-ab-1234",
            "expected_at": (now + timedelta(minutes=5)).isoformat(),
            "expiry_at": (now + timedelta(hours=3)).isoformat(),
        },
    )
    assert reg.status_code == 201
    v = reg.json()
    assert v["entry_reference"].startswith("NST-")
    assert v["vehicle_number"] == "KA-01-AB-1234"
    assert v["visitor_category"] == "service_provider"

    # Resident approves -> security logs entry
    client.post(
        f"/api/visitors/{v['id']}/approval",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"decision": "approved"},
    )
    entry = client.post(
        f"/api/visitors/{v['id']}/entry",
        headers={"Authorization": "Bearer token-security"},
    )
    assert entry.status_code == 200

    # Duplicate entry attempt for already checked-in visitor is rejected
    dup_entry = client.post(
        f"/api/visitors/{v['id']}/entry",
        headers={"Authorization": "Bearer token-security"},
    )
    assert dup_entry.status_code == 409
    assert dup_entry.json()["error_code"] == "DUPLICATE_ACTIVE_ENTRY"

    # Duplicate registration while visitor is currently inside is also rejected
    dup_reg = client.post(
        "/api/visitors",
        headers={"Authorization": "Bearer token-security"},
        json={
            "host_apartment_id": APT_A101,
            "visitor_name": "Kiran Patel",
            "mobile_number": "+1-555-0190",
            "visitor_category": "service_provider",
            "purpose": "Duplicate check-in attempt",
            "expected_at": (now + timedelta(minutes=10)).isoformat(),
            "expiry_at": (now + timedelta(hours=2)).isoformat(),
        },
    )
    assert dup_reg.status_code == 409
    assert dup_reg.json()["error_code"] == "DUPLICATE_ACTIVE_ENTRY"

    # Search by mobile number and filter by category
    searched = client.get(
        "/api/visitors?q=0190&category=service_provider",
        headers={"Authorization": "Bearer token-security"},
    )
    assert searched.status_code == 200
    assert searched.json()["total"] == 1


def test_delivery_tracking_security_alerts_and_daily_report_permissions(
    client: TestClient,
) -> None:
    # Security records delivery for Unit A101 -> resident gets notified
    deliv = client.post(
        "/api/security/deliveries",
        headers={"Authorization": "Bearer token-security"},
        json={
            "apartment_id": APT_A101,
            "resident_name": "Aarav Mehta",
            "delivery_type": "medicine",
            "vendor_or_carrier": "MedQuick Pharmacy",
            "courier_name": "Vikram Singh",
            "courier_mobile": "+1-555-0188",
            "tracking_reference": "MQ-991",
        },
    )
    assert deliv.status_code == 201
    delivery_id = deliv.json()["id"]
    assert deliv.json()["status"] == "notified"

    # Resident 2 cannot view or collect Resident 1's delivery
    res2_list = client.get(
        "/api/security/deliveries",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert res2_list.status_code == 200
    assert res2_list.json() == []

    res2_patch = client.patch(
        f"/api/security/deliveries/{delivery_id}/status",
        headers={"Authorization": "Bearer token-resident-2"},
        json={"status": "collected"},
    )
    assert res2_patch.status_code == 403

    # Resident 1 sees and collects own delivery
    res1_patch = client.patch(
        f"/api/security/deliveries/{delivery_id}/status",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"status": "collected"},
    )
    assert res1_patch.status_code == 200
    assert res1_patch.json()["status"] == "collected"

    # Security creates emergency alert -> admin receives notification
    alert = client.post(
        "/api/security/alerts",
        headers={"Authorization": "Bearer token-security"},
        json={
            "title": "Unauthorized tailgating attempt",
            "description": "Unregistered vehicle attempted tailgating behind resident car.",
            "alert_type": "unauthorized_entry",
            "severity": "critical",
            "location": "Main Boom Barrier",
        },
    )
    assert alert.status_code == 201
    alert_id = alert.json()["id"]

    # Resident cannot read security alerts or daily report
    assert (
        client.get(
            "/api/security/alerts",
            headers={"Authorization": "Bearer token-resident-1"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/security/reports/daily",
            headers={"Authorization": "Bearer token-resident-1"},
        ).status_code
        == 403
    )

    # Admin sees notification and resolves alert
    admin_notifs = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-admin"},
    ).json()
    assert any(n["event_type"] == "security_alert" for n in admin_notifs["items"])

    resolved = client.patch(
        f"/api/security/alerts/{alert_id}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "resolved"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    # Security dashboard & daily report work for security & admin
    dash = client.get(
        "/api/security/dashboard",
        headers={"Authorization": "Bearer token-security"},
    )
    assert dash.status_code == 200
    assert dash.json()["delivery_entries_today"] >= 1

    today_str = date.today().isoformat()
    report = client.get(
        f"/api/security/reports/daily?date={today_str}",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert report.status_code == 200
    assert report.json()["report_date"] == today_str
