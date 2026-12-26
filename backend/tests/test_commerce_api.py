from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(db_session):
    app = create_app()
    with TestClient(app) as c:
        yield c


def _headers(client: TestClient, **profile) -> dict[str, str]:
    payload = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
    payload.update(profile)
    r = client.post("/api/eval/token", json=payload)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_search_restaurants_and_menu_r001_d0001(client: TestClient) -> None:
    h = _headers(client)
    res = client.get("/api/restaurants?city=Bengaluru&open_only=true", headers=h)
    assert res.status_code == 200
    data = res.json()
    assert data["count"] > 0
    assert all(r["is_open"] is True for r in data["restaurants"])
    assert all(r["estimated_eta_minutes"] >= 10 for r in data["restaurants"])
    # Safe top_matching_dishes included without extra get_menu round-trips
    for r in data["restaurants"]:
        assert "top_matching_dishes" in r
        assert len(r["top_matching_dishes"]) <= 3
        for d in r["top_matching_dishes"]:
            assert d["veg_type"] == "veg"
            assert "peanut" not in d["allergens"]

    # Spice level 0 filter works (dataset includes 0)
    mild = client.get("/api/restaurants/R001/menu?min_spice=0&max_spice=5", headers=h)
    assert mild.status_code == 200
    menu = mild.json()
    assert menu["restaurant"]["id"] == "R001"
    assert menu["total_dishes"] == 25
    d0001 = next(d for d in menu["dishes"] if d["id"] == "D0001")
    assert d0001["name"] == "Mysore Masala Dosa"
    assert d0001["is_safe_for_user"] is True

    # Add D0001 to cart (₹343 <= ₹500)
    added = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    assert added.status_code == 200, added.text
    cart = added.json()
    assert cart["subtotal"] == 343
    assert cart["eta_minutes"] >= 10


def test_order_preview_place_lifecycle_and_cancel(client: TestClient) -> None:
    h = _headers(client, budget=1000)
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h).status_code == 200

    prev = client.post("/api/orders/preview", headers=h)
    assert prev.status_code == 200, prev.text
    p = prev.json()
    assert p["confirmation_id"].startswith("cfm_")
    assert p["requires_high_value_confirm"] is False

    placed = client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]}, headers=h)
    assert placed.status_code == 200, placed.text
    order = placed.json()
    assert order["status"] == "PLACED"
    oid = order["order_id"]

    # Cart cleared after placing order
    cart_after = client.get("/api/cart", headers=h).json()
    assert cart_after["item_count"] == 0

    # Walk exact lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    expected_steps = ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    for exp in expected_steps:
        adv = client.post(f"/api/orders/{oid}/advance", headers=h)
        assert adv.status_code == 200
        assert adv.json()["status"] == exp

    # Cannot cancel delivered order
    bad_cancel = client.post(f"/api/orders/{oid}/cancel", json={"reason": "Too late"}, headers=h)
    assert bad_cancel.status_code == 400
    assert bad_cancel.json()["code"] == "ORDER_NOT_CANCELLABLE"

    # Place another order and cancel while PLACED
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h).status_code == 200
    cid2 = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    oid2 = client.post("/api/orders", json={"confirmation_id": cid2}, headers=h).json()["order_id"]
    cancel_ok = client.post(f"/api/orders/{oid2}/cancel", json={"reason": "Changed mind"}, headers=h)
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["status"] == "CANCELLED"


def test_closed_restaurant_and_cart_mutations(client: TestClient, db_session) -> None:
    from app.models.catalog import Dish

    closed_dish = db_session.query(Dish).filter(Dish.restaurant_id == "R013", Dish.veg_type == "veg").first()
    assert closed_dish is not None

    h = _headers(client, diet="nonveg", allergens=[], budget=2000)
    blocked = client.post("/api/cart/items", json={"dish_id": closed_dish.id, "quantity": 1}, headers=h)
    assert blocked.status_code == 400
    assert blocked.json()["code"] == "RESTAURANT_CLOSED"

    # Address CRUD updates ETA calculation
    addr = client.post(
        "/api/users/addresses",
        json={"label": "Office", "line1": "Indiranagar", "city": "Bengaluru", "lat": 12.9784, "lng": 77.6408},
        headers=h,
    )
    assert addr.status_code == 201
    addr_id = addr.json()["id"]
    assert client.put("/api/cart/address", json={"address_id": addr_id}, headers=h).status_code == 200
