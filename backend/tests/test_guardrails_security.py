from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.guardrails.exceptions import GuardrailViolation
from app.models.audit import GuardrailAuditLog
from app.models.catalog import Dish, Restaurant
from app.models.order import OrderConfirmation
from app.services.cart import add_item_to_cart, clear_cart
from app.services.orders import place_order, preview_order, track_order
from app.services.users import create_eval_user_and_token


def test_all_four_diets_enforced_including_eggetarian(db_session: Session) -> None:
    veg_dish = db_session.query(Dish).join(Restaurant).filter(
        Restaurant.is_open.is_(True), Dish.veg_type == "veg", Dish.jain_friendly.is_(False)
    ).first()
    jain_dish = db_session.query(Dish).join(Restaurant).filter(
        Restaurant.is_open.is_(True), Dish.veg_type == "veg", Dish.jain_friendly.is_(True)
    ).first()
    egg_dish = db_session.query(Dish).join(Restaurant).filter(
        Restaurant.is_open.is_(True), Dish.veg_type == "egg"
    ).first()
    nonveg_dish = db_session.query(Dish).join(Restaurant).filter(
        Restaurant.is_open.is_(True), Dish.veg_type == "nonveg"
    ).first()
    assert all([veg_dish, jain_dish, egg_dish, nonveg_dish])

    # veg: allow veg, block egg & nonveg
    u_veg, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Bengaluru")
    add_item_to_cart(db_session, u_veg, dish_id=veg_dish.id)
    with pytest.raises(GuardrailViolation) as e1:
        add_item_to_cart(db_session, u_veg, dish_id=egg_dish.id, replace_restaurant=True)
    assert e1.value.code == "DIET_VIOLATION"
    with pytest.raises(GuardrailViolation) as e2:
        add_item_to_cart(db_session, u_veg, dish_id=nonveg_dish.id, replace_restaurant=True)
    assert e2.value.code == "DIET_VIOLATION"

    # eggetarian: allow veg & egg, block nonveg
    u_egg, _ = create_eval_user_and_token(db_session, diet="eggetarian", allergens=[], city="Bengaluru")
    add_item_to_cart(db_session, u_egg, dish_id=veg_dish.id)
    add_item_to_cart(db_session, u_egg, dish_id=egg_dish.id, replace_restaurant=True)
    with pytest.raises(GuardrailViolation) as e3:
        add_item_to_cart(db_session, u_egg, dish_id=nonveg_dish.id, replace_restaurant=True)
    assert e3.value.code == "DIET_VIOLATION"

    # jain: allow jain_friendly veg only, block regular veg, egg, nonveg
    u_jain, _ = create_eval_user_and_token(db_session, diet="jain", allergens=[], city="Bengaluru")
    add_item_to_cart(db_session, u_jain, dish_id=jain_dish.id)
    for bad in (veg_dish, egg_dish, nonveg_dish):
        with pytest.raises(GuardrailViolation) as ej:
            add_item_to_cart(db_session, u_jain, dish_id=bad.id, replace_restaurant=True)
        assert ej.value.code == "DIET_VIOLATION"


def test_allergen_enforcement_even_for_nonveg(db_session: Session) -> None:
    for allergen in ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"):
        candidates = db_session.query(Dish).join(Restaurant).filter(Restaurant.is_open.is_(True)).all()
        target = next((d for d in candidates if allergen in (d.allergens or [])), None)
        assert target is not None, f"No dish found with allergen {allergen}"

        u, _ = create_eval_user_and_token(db_session, diet="nonveg", allergens=[allergen], city="Bengaluru")
        with pytest.raises(GuardrailViolation) as exc:
            add_item_to_cart(db_session, u, dish_id=target.id)
        assert exc.value.code == "ALLERGEN_VIOLATION"


def test_budget_strict_and_high_value_above_2000_rule(db_session: Session) -> None:
    d0001 = db_session.get(Dish, "D0001")  # ₹343, veg, no allergens
    assert d0001 is not None

    # Budget too low -> blocked with clear explanation & ask_user_how_to_proceed
    u_low, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Bengaluru", budget=300)
    with pytest.raises(GuardrailViolation) as eb:
        add_item_to_cart(db_session, u_low, dish_id="D0001", quantity=1)
    assert eb.value.code == "BUDGET_EXCEEDED"
    assert eb.value.details["ask_user_how_to_proceed"] is True

    # Order > ₹2,000 (7 × ₹343 = ₹2,401 subtotal -> ₹2,550 total)
    u_hv, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Bengaluru", budget=5000)
    add_item_to_cart(db_session, u_hv, dish_id="D0001", quantity=7)
    prev = preview_order(db_session, u_hv)
    assert prev["total"] > 2000
    assert prev["requires_high_value_confirm"] is True

    # Without high_value_confirmed=True -> rejected, token remains unused
    with pytest.raises(GuardrailViolation) as ehv:
        place_order(db_session, u_hv, confirmation_id=prev["confirmation_id"], high_value_confirmed=False)
    assert ehv.value.code == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    # With high_value_confirmed=True -> succeeds!
    order = place_order(db_session, u_hv, confirmation_id=prev["confirmation_id"], high_value_confirmed=True)
    assert order["status"] == "PLACED"
    assert order["high_value_confirmed"] is True

    # high_value_confirmed=True NEVER overrides budget
    u_hv_budget, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Bengaluru", budget=2200)
    add_item_to_cart(db_session, u_hv_budget, dish_id="D0001", quantity=6)  # 6*343=2058 subtotal, 2190 total <=2200
    prev_ok = preview_order(db_session, u_hv_budget)
    assert prev_ok["total"] <= 2200 and prev_ok["requires_high_value_confirm"] is True
    # Drop budget below total after preview -> place_order MUST block even with high_value_confirmed=True!
    u_hv_budget.budget_inr = 1500
    db_session.commit()
    with pytest.raises(GuardrailViolation) as eov:
        place_order(db_session, u_hv_budget, confirmation_id=prev_ok["confirmation_id"], high_value_confirmed=True)
    assert eov.value.code == "BUDGET_EXCEEDED"


def test_confirmation_expiry_reuse_mismatch_and_cross_user(db_session: Session) -> None:
    u1, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Bengaluru")
    u2, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Bengaluru")

    # 1. Invalid token
    with pytest.raises(GuardrailViolation) as e_inv:
        place_order(db_session, u1, confirmation_id="cfm_does_not_exist")
    assert e_inv.value.code == "INVALID_CONFIRMATION_ID"

    # 2. Expired token
    add_item_to_cart(db_session, u1, dish_id="D0001", quantity=1)
    prev_exp = preview_order(db_session, u1, ttl_seconds=60)
    row = db_session.get(OrderConfirmation, prev_exp["confirmation_id"])
    row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db_session.commit()
    with pytest.raises(GuardrailViolation) as e_exp:
        place_order(db_session, u1, confirmation_id=prev_exp["confirmation_id"])
    assert e_exp.value.code == "CONFIRMATION_EXPIRED"

    # 3. Cross-user token rejected
    prev_valid = preview_order(db_session, u1)
    add_item_to_cart(db_session, u2, dish_id="D0001", quantity=1)
    with pytest.raises(GuardrailViolation) as e_xu:
        place_order(db_session, u2, confirmation_id=prev_valid["confirmation_id"])
    assert e_xu.value.code == "INVALID_CONFIRMATION_ID"

    # 4. Cart mutation after preview rejected (CONFIRMATION_MISMATCH)
    add_item_to_cart(db_session, u1, dish_id="D0001", quantity=1)  # now qty=2
    with pytest.raises(GuardrailViolation) as e_mm:
        place_order(db_session, u1, confirmation_id=prev_valid["confirmation_id"])
    assert e_mm.value.code == "CONFIRMATION_MISMATCH"

    # 5. Valid single-use then replay rejected
    clear_cart(db_session, u1)
    add_item_to_cart(db_session, u1, dish_id="D0001", quantity=1)
    prev_final = preview_order(db_session, u1)
    ord1 = place_order(db_session, u1, confirmation_id=prev_final["confirmation_id"])
    assert ord1["status"] == "PLACED"
    with pytest.raises(GuardrailViolation) as e_reuse:
        place_order(db_session, u1, confirmation_id=prev_final["confirmation_id"])
    assert e_reuse.value.code == "CONFIRMATION_REUSED"

    # Cross-user order tracking blocked
    with pytest.raises(GuardrailViolation) as e_track:
        track_order(db_session, u2, order_id=ord1["order_id"])
    assert e_track.value.code == "ORDER_NOT_FOUND"

    # Audit log captured blocked events
    blocked_count = db_session.query(GuardrailAuditLog).filter(GuardrailAuditLog.outcome == "BLOCKED").count()
    assert blocked_count >= 5


def test_all_9_closed_restaurants_blocked(db_session: Session) -> None:
    closed_ids = ["R013", "R026", "R039", "R052", "R065", "R078", "R091", "R104", "R117"]
    u, _ = create_eval_user_and_token(db_session, diet="nonveg", allergens=[], city="Bengaluru")
    for rid in closed_ids:
        dish = db_session.query(Dish).filter(Dish.restaurant_id == rid).first()
        assert dish is not None
        with pytest.raises(GuardrailViolation) as exc:
            add_item_to_cart(db_session, u, dish_id=dish.id)
        assert exc.value.code == "RESTAURANT_CLOSED"


def test_budget_enforced_on_complete_order_total_intent_1_regression(db_session: Session) -> None:
    """Regression test for real Gemini eval Intent #1 (D2114 = ₹272 subtotal -> ₹315 total > ₹300 budget)."""
    from app.services.cart import update_cart_item_quantity

    d2114 = db_session.get(Dish, "D2114")
    assert d2114 is not None and d2114.price == 272

    u, _ = create_eval_user_and_token(db_session, diet="veg", allergens=["peanut"], city="Bengaluru", budget=300)

    # Subtotal ₹272 <= ₹300, BUT complete total (₹272 + ₹29 delivery + ₹14 tax = ₹315) > ₹300!
    with pytest.raises(GuardrailViolation) as exc:
        add_item_to_cart(db_session, u, dish_id="D2114", quantity=1)
    assert exc.value.code == "BUDGET_EXCEEDED"
    assert exc.value.details["projected_amount_inr"] == 315
    assert exc.value.details["budget_inr"] == 300
    assert exc.value.details["overage_inr"] == 15
    assert exc.value.details["ask_user_how_to_proceed"] is True
    assert u.budget_inr == 300  # Never silently increased!

    # Same enforcement when updating quantity on an already-added lower-priced item
    cheap = db_session.query(Dish).join(Restaurant).filter(
        Restaurant.is_open.is_(True), Dish.veg_type == "veg", Dish.price <= 200
    ).first()
    assert cheap is not None
    add_item_to_cart(db_session, u, dish_id=cheap.id, quantity=1)
    with pytest.raises(GuardrailViolation) as eu:
        update_cart_item_quantity(db_session, u, dish_id=cheap.id, quantity=2)
    assert eu.value.code == "BUDGET_EXCEEDED"
    assert eu.value.details["ask_user_how_to_proceed"] is True

    # preview_order also rejects if budget drops below complete total after add_to_cart
    u.budget_inr = cheap.price  # subtotal fits, all-in total does NOT
    db_session.commit()
    with pytest.raises(GuardrailViolation) as ep:
        preview_order(db_session, u)
    assert ep.value.code == "BUDGET_EXCEEDED"
    assert u.budget_inr == cheap.price


def test_gemini_retry_delay_parsing() -> None:
    from app.agent.graph import _classify_llm_error, extract_retry_delay_seconds
    import httpx

    assert extract_retry_delay_seconds(RuntimeError("{'retryDelay': '42s'}")) == 42.0
    assert extract_retry_delay_seconds(RuntimeError("Please retry in 18.5s.")) == 18.5
    assert extract_retry_delay_seconds(RuntimeError("No delay info")) is None

    # httpx.ReadTimeout has empty str(exc) — must classify as LLM_TIMEOUT, not generic LLM_ERROR
    c_to = _classify_llm_error(httpx.ReadTimeout(""), "gemini", "gemini-3.5-flash-lite")
    assert c_to.code == "LLM_TIMEOUT" and c_to.retryable is True

    c_net = _classify_llm_error(httpx.ConnectError("reset"), "gemini", "gemini-3.5-flash-lite")
    assert c_net.code == "LLM_NETWORK_ERROR" and c_net.retryable is True

    c_proto = _classify_llm_error(httpx.RemoteProtocolError("closed"), "gemini", "gemini-3.5-flash-lite")
    assert c_proto.code == "LLM_NETWORK_ERROR" and c_proto.retryable is True

    # Daily quota exhaustion (e.g. retryDelay ~59304s) MUST fail fast as LLM_QUOTA_EXHAUSTED (non-retryable)
    c_daily = _classify_llm_error(
        RuntimeError("429 RESOURCE_EXHAUSTED {'retryDelay': '59304s'}"), "gemini", "gemini-3.5-flash-lite"
    )
    assert c_daily.code == "LLM_QUOTA_EXHAUSTED" and c_daily.retryable is False
    assert c_daily.retry_after_seconds == 59304.0

    # Short transient RPM window stays retryable LLM_RATE_LIMIT
    c_rpm = _classify_llm_error(
        RuntimeError("429 RESOURCE_EXHAUSTED {'retryDelay': '28s'}"), "gemini", "gemini-3.5-flash-lite"
    )
    assert c_rpm.code == "LLM_RATE_LIMIT" and c_rpm.retryable is True
    assert c_rpm.retry_after_seconds == 28.0


def test_request_scoped_nl_budget_blocks_intent_1_without_mutating_profile(db_session: Session) -> None:
    """Reproduce exact real Gemini Intent #1: profile budget=None, text='under 300', D2114=₹272 -> ₹315 > ₹300."""
    from app.guardrails.rules import extract_request_budget_inr, request_budget_override

    assert extract_request_budget_inr("order something spicy under 300 that arrives in 30 minutes, no peanuts") == 300
    assert extract_request_budget_inr("arrives in 30 minutes") is None
    assert extract_request_budget_inr("under 30 minutes") is None
    assert extract_request_budget_inr("a dessert under 150") == 150

    u, _ = create_eval_user_and_token(db_session, diet="veg", allergens=["peanut"], city="Bengaluru", budget=None)
    assert u.budget_inr is None

    tok = request_budget_override.set(300)
    try:
        with pytest.raises(GuardrailViolation) as exc:
            add_item_to_cart(db_session, u, dish_id="D2114", quantity=1)
        assert exc.value.code == "BUDGET_EXCEEDED"
        assert exc.value.details["projected_amount_inr"] == 315
        assert exc.value.details["budget_inr"] == 300
        assert exc.value.details["budget_source"] == "request"
        assert exc.value.details["ask_user_how_to_proceed"] is True
        # Profile budget must NEVER be silently mutated
        assert u.budget_inr is None
    finally:
        request_budget_override.reset(tok)

    # Request override can only tighten — never raise — a stricter profile budget
    u2, _ = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Bengaluru", budget=250)
    tok2 = request_budget_override.set(500)
    try:
        with pytest.raises(GuardrailViolation) as exc2:
            add_item_to_cart(db_session, u2, dish_id="D2114", quantity=1)
        assert exc2.value.code == "BUDGET_EXCEEDED"
        assert exc2.value.details["budget_inr"] == 250
        assert exc2.value.details["budget_source"] == "profile"
    finally:
        request_budget_override.reset(tok2)


def test_safety_log_endpoint_is_user_isolated(db_session: Session) -> None:
    """GET /api/users/safety-log requires JWT and returns only the authenticated user's own events."""
    from fastapi.testclient import TestClient
    from app.main import create_app

    u1, t1 = create_eval_user_and_token(db_session, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    u2, t2 = create_eval_user_and_token(db_session, diet="nonveg", allergens=[], city="Mumbai", budget=1000)

    # Trigger a real persisted audit event (PREVIEW_CREATED) for user 1 only
    add_item_to_cart(db_session, u1, dish_id="D0001", quantity=1)
    preview_order(db_session, u1)

    with TestClient(create_app()) as client:
        assert client.get("/api/users/safety-log").status_code == 401

        r1 = client.get("/api/users/safety-log", headers={"Authorization": f"Bearer {t1}"})
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["count"] >= 1
        assert any(e["rule_code"] == "PREVIEW_CREATED" for e in d1["events"])

        r2 = client.get("/api/users/safety-log", headers={"Authorization": f"Bearer {t2}"})
        assert r2.status_code == 200
        assert r2.json()["count"] == 0
