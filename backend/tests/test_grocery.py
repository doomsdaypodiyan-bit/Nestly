"""Grocery requests, demo vendor quotes, and group order approval tests."""

from datetime import date, timedelta
from fastapi.testclient import TestClient

from tests.conftest import GROUP_ORDER_1_ID, VENDOR_1_ID, VENDOR_2_ID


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


def test_unit_normalization_vendor_comparison_and_price_change_invalidation(
    client: TestClient,
) -> None:
    delivery_day = (date.today() + timedelta(days=3)).isoformat()

    # Resident 1 requests 500 g Tomatoes; Resident 2 requests 2 kg Tomatoes
    client.post(
        "/api/grocery-requests",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "product": "Organic Tomatoes",
            "quantity": 500,
            "unit": "g",
            "requested_for": delivery_day,
        },
    )
    client.post(
        "/api/grocery-requests",
        headers={"Authorization": "Bearer token-resident-2"},
        json={
            "product": "Organic Tomatoes",
            "quantity": 2,
            "unit": "kg",
            "requested_for": delivery_day,
        },
    )
    # Resident 2 also adds incompatible unit (pack) -> mismatch warning
    client.post(
        "/api/grocery-requests",
        headers={"Authorization": "Bearer token-resident-2"},
        json={
            "product": "Basmati Rice",
            "quantity": 1,
            "unit": "pack",
            "requested_for": delivery_day,
        },
    )
    client.post(
        "/api/grocery-requests",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "product": "Basmati Rice",
            "quantity": 2,
            "unit": "kg",
            "requested_for": delivery_day,
        },
    )

    agg = client.get(
        "/api/grocery-requests/aggregate",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert agg.status_code == 200
    agg_body = agg.json()
    tomato_bucket = next(i for i in agg_body["items"] if i["product"] == "Organic Tomatoes")
    assert tomato_bucket["normalized_unit"] == "kg"
    assert tomato_bucket["total_quantity"] == 2.5
    assert any("basmati rice" in w.lower() for w in agg_body["unit_mismatches"])

    # Compare vendors (cheaper Vendor 2 appears first, demo labeled)
    comp = client.get(
        "/api/vendors/compare?product=Tomatoes",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert comp.status_code == 200
    opts = comp.json()
    assert len(opts) == 2
    assert opts[0]["vendor_id"] == VENDOR_2_ID
    assert opts[0]["source_type"] == "demo"

    # Admin proposes group order -> pending approvals
    prop = client.post(
        "/api/group-orders/propose",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "vendor_id": VENDOR_2_ID,
            "product": "Organic Tomatoes",
            "requested_for": delivery_day,
        },
    )
    assert prop.status_code == 201
    new_order = prop.json()
    assert new_order["approval_status"] == "pending"

    # Placing unapproved order is blocked with 403 ORDER_NOT_APPROVED
    unapproved_place = client.patch(
        f"/api/group-orders/{new_order['id']}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"order_status": "placed"},
    )
    assert unapproved_place.status_code == 403
    assert unapproved_place.json()["error_code"] == "ORDER_NOT_APPROVED"

    # Both residents approve -> order approved
    client.post(
        f"/api/group-orders/{new_order['id']}/approval",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"decision": "approved"},
    )
    both = client.post(
        f"/api/group-orders/{new_order['id']}/approval",
        headers={"Authorization": "Bearer token-resident-2"},
        json={"decision": "approved"},
    )
    assert both.json()["approval_status"] == "approved"

    # Price change invalidates stale participant approvals!
    price_change = client.patch(
        f"/api/group-orders/{new_order['id']}/price",
        headers={"Authorization": "Bearer token-admin"},
        json={"total_estimate": 9.99},
    )
    assert price_change.status_code == 200
    reset_order = price_change.json()
    assert reset_order["approval_status"] == "pending"
    assert all(p["approval_status"] == "pending" for p in reset_order["participants"])
