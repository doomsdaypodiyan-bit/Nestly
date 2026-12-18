"""Grocery requests, demo vendor quotes, and group order approval tests."""

from datetime import date, timedelta
from fastapi.testclient import TestClient

from tests.conftest import GROUP_ORDER_1_ID, VENDOR_1_ID


def test_resident_grocery_and_group_order_approval_isolation(client: TestClient) -> None:
    req = client.post(
        "/api/grocery-requests",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "product": "Organic Tomatoes",
            "quantity": 3,
            "unit": "kg",
            "requested_for": (date.today() + timedelta(days=2)).isoformat(),
        },
    )
    assert req.status_code == 201
    assert req.json()["status"] == "open"

    quotes = client.get(
        f"/api/vendors/{VENDOR_1_ID}/quotes",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert quotes.status_code == 200
    assert quotes.json()[0]["source_type"] == "demo"

    # Non-participant Resident 2 cannot approve Resident 1's group order
    non_part = client.post(
        f"/api/group-orders/{GROUP_ORDER_1_ID}/approval",
        headers={"Authorization": "Bearer token-resident-2"},
        json={"decision": "approved"},
    )
    assert non_part.status_code == 403

    # Participant Resident 1 approves
    part_approve = client.post(
        f"/api/group-orders/{GROUP_ORDER_1_ID}/approval",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"decision": "approved"},
    )
    assert part_approve.status_code == 200
    assert part_approve.json()["approval_status"] == "approved"
    assert part_approve.json()["order_status"] == "placed"
