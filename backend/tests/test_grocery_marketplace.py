"""Tests for AI-Powered Grocery Marketplace, Shopping Cart, Individual Orders & Group Purchasing."""

from datetime import date, timedelta
from fastapi.testclient import TestClient

from tests.conftest import CAT_PRODUCE_ID, PROD_BREAD_ID, PROD_TOMATOES_ID


def test_admin_can_create_and_update_marketplace_product_and_resident_cannot(
    client: TestClient,
) -> None:
    res_forbidden = client.post(
        "/api/marketplace/products",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "category_id": CAT_PRODUCE_ID,
            "name": "Fresh Strawberries",
            "unit": "pack",
            "price": 5.0,
            "bulk_price": 3.5,
            "min_bulk_quantity": 10,
            "stock_quantity": 20,
        },
    )
    assert res_forbidden.status_code == 403

    created = client.post(
        "/api/marketplace/products",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "category_id": CAT_PRODUCE_ID,
            "name": "Fresh Strawberries",
            "description": "Sweet hillside strawberries.",
            "unit": "pack",
            "price": 5.0,
            "bulk_price": 3.5,
            "min_bulk_quantity": 10,
            "stock_quantity": 20,
        },
    )
    assert created.status_code == 201
    prod_id = created.json()["id"]
    assert created.json()["stock_quantity"] == 20.0

    updated = client.patch(
        f"/api/marketplace/products/{prod_id}",
        headers={"Authorization": "Bearer token-admin"},
        json={"price": 4.75, "stock_quantity": 35},
    )
    assert updated.status_code == 200
    assert updated.json()["price"] == 4.75
    assert updated.json()["stock_quantity"] == 35.0


def test_shopping_cart_and_individual_order_stock_and_cancel_workflow(
    client: TestClient,
) -> None:
    # Cannot exceed stock (15 loaves available)
    too_much = client.post(
        "/api/marketplace/cart/items",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"product_id": PROD_BREAD_ID, "quantity": 99},
    )
    assert too_much.status_code == 409

    # Add 2 loaves ($4.20 each -> $8.40 subtotal + $2.50 delivery = $10.90)
    cart_res = client.post(
        "/api/marketplace/cart/items",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"product_id": PROD_BREAD_ID, "quantity": 2},
    )
    assert cart_res.status_code == 200
    cart = cart_res.json()
    assert cart["subtotal"] == 8.40
    assert cart["delivery_charge"] == 2.50
    assert cart["total_price"] == 10.90

    # Place collection order ($0 delivery)
    order_res = client.post(
        "/api/marketplace/orders",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"fulfillment_type": "collection", "notes": "Evening pickup"},
    )
    assert order_res.status_code == 201
    order = order_res.json()
    assert order["order_reference"].startswith("GRO-")
    assert order["delivery_charge"] == 0.0
    assert order["total_price"] == 8.40
    assert order["status"] == "order_placed"

    # Cart should now be empty & bread stock decremented from 15 to 13
    empty_cart = client.get(
        "/api/marketplace/cart",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()
    assert empty_cart["item_count"] == 0

    products = client.get(
        "/api/marketplace/products",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()
    bread = next(p for p in products if p["id"] == PROD_BREAD_ID)
    assert bread["stock_quantity"] == 13.0

    # Resident cancels while still order_placed -> stock restored to 15
    cancelled = client.patch(
        f"/api/marketplace/orders/{order['id']}/status",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"status": "cancelled"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    products_after = client.get(
        "/api/marketplace/products",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()
    bread_after = next(p for p in products_after if p["id"] == PROD_BREAD_ID)
    assert bread_after["stock_quantity"] == 15.0


def test_admin_order_progression_and_resident_isolation(client: TestClient) -> None:
    client.post(
        "/api/marketplace/cart/items",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"product_id": PROD_TOMATOES_ID, "quantity": 10},
    )
    order = client.post(
        "/api/marketplace/orders",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"fulfillment_type": "delivery"},
    ).json()
    # Subtotal $32.00 >= $25 -> free delivery
    assert order["delivery_charge"] == 0.0
    assert order["total_price"] == 32.0

    # Resident 2 cannot view or modify Resident 1's order
    r2_orders = client.get(
        "/api/marketplace/orders",
        headers={"Authorization": "Bearer token-resident-2"},
    ).json()
    assert len(r2_orders) == 0

    r2_patch = client.patch(
        f"/api/marketplace/orders/{order['id']}/status",
        headers={"Authorization": "Bearer token-resident-2"},
        json={"status": "cancelled"},
    )
    assert r2_patch.status_code == 403

    # Admin progresses order status
    for next_st in ("confirmed", "processing", "ready_for_delivery", "delivered"):
        upd = client.patch(
            f"/api/marketplace/orders/{order['id']}/status",
            headers={"Authorization": "Bearer token-admin"},
            json={"status": next_st},
        )
        assert upd.status_code == 200
        assert upd.json()["status"] == next_st


def test_group_purchase_target_reached_and_admin_approval_gate(
    client: TestClient,
) -> None:
    camp_res = client.post(
        "/api/marketplace/group-campaigns",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "product_id": PROD_BREAD_ID,
            "target_quantity": 8,
            "expires_in_hours": 48,
        },
    )
    assert camp_res.status_code == 201
    camp = camp_res.json()
    assert camp["status"] == "open"
    assert camp["bulk_unit_price"] == 2.90

    # Resident 1 joins 5 loaves
    j1 = client.post(
        f"/api/marketplace/group-campaigns/{camp['id']}/join",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"quantity": 5},
    )
    assert j1.status_code == 200
    assert j1.json()["current_quantity"] == 5.0
    assert j1.json()["status"] == "open"
    assert j1.json()["participants"][0]["estimated_cost"] == round(5 * 2.90, 2)

    # Admin cannot place bulk order before approval
    pre_order = client.patch(
        f"/api/marketplace/group-campaigns/{camp['id']}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "ordered"},
    )
    assert pre_order.status_code == 409

    # Resident 2 joins 4 loaves -> total 9 >= 8 -> target_reached
    j2 = client.post(
        f"/api/marketplace/group-campaigns/{camp['id']}/join",
        headers={"Authorization": "Bearer token-resident-2"},
        json={"quantity": 4},
    )
    assert j2.status_code == 200
    assert j2.json()["current_quantity"] == 9.0
    assert j2.json()["status"] == "target_reached"

    # Resident cannot approve bulk purchase
    res_approve_forbidden = client.post(
        f"/api/marketplace/group-campaigns/{camp['id']}/approve",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert res_approve_forbidden.status_code == 403

    # Resident 1 received target_reached notification
    notifs = client.get(
        "/api/notifications",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()["items"]
    assert any(n["event_type"] == "group_purchase_target_reached" for n in notifs)

    # Admin approves bulk purchasing, then sets ordered
    approved = client.post(
        f"/api/marketplace/group-campaigns/{camp['id']}/approve",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "admin_approved"

    ordered = client.patch(
        f"/api/marketplace/group-campaigns/{camp['id']}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "ordered"},
    )
    assert ordered.status_code == 200
    assert ordered.json()["status"] == "ordered"


def test_ai_grocery_agent_demand_analysis_and_recommendation_creation(
    client: TestClient,
) -> None:
    req_day = (date.today() + timedelta(days=2)).isoformat()
    # Two residents request Organic Tomatoes -> qualifies for AI bulk recommendation
    for tok, qty in (("token-resident-1", 4), ("token-resident-2", 5)):
        r = client.post(
            "/api/grocery-requests",
            headers={"Authorization": f"Bearer {tok}"},
            json={
                "product": "Organic Tomatoes",
                "quantity": qty,
                "unit": "kg",
                "requested_for": req_day,
            },
        )
        assert r.status_code == 201

    # Resident can run read-only analysis, but cannot publish recommendations
    res_publish_denied = client.post(
        "/api/marketplace/ai-analyze?create_recommendations=true",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert res_publish_denied.status_code == 403

    # Agent orchestrator calls real analyze_grocery_demand tool
    agent_res = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Analyze community grocery demand for bulk savings"},
    )
    assert agent_res.status_code == 200
    body = agent_res.json()
    assert body["domain"] == "procurement"
    assert any(t["tool"] == "analyze_grocery_demand" for t in body["tool_traces"])

    # Admin publishes AI-recommended group campaign
    admin_analysis = client.post(
        "/api/marketplace/ai-analyze?create_recommendations=true",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert admin_analysis.status_code == 200
    payload = admin_analysis.json()
    assert len(payload["recommendations"]) >= 1
    top = payload["recommendations"][0]
    assert top["product_name"] == "Organic Tomatoes"
    assert top["combined_demand_quantity"] == 9.0
    assert top["unique_residents"] == 2
    assert top["regular_price"] == 3.20
    assert top["bulk_price"] == 2.15
    assert len(payload["created_campaign_ids"]) == 1

    # Confirm created campaign requires human admin approval (not auto-ordered)
    campaigns = client.get(
        "/api/marketplace/group-campaigns",
        headers={"Authorization": "Bearer token-resident-1"},
    ).json()
    tomato_camp = next(c for c in campaigns if c["id"] == payload["created_campaign_ids"][0])
    assert tomato_camp["recommended_by_ai"] is True
    assert tomato_camp["status"] == "open"
    assert tomato_camp["approved_by"] is None
