from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(db_session, monkeypatch):
    # Force deterministic mock mode explicitly for unit tests (flagged is_real_llm=False)
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    from app.config import get_settings

    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def _eval_headers(client: TestClient, **profile) -> dict[str, str]:
    payload = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
    payload.update(profile)
    r = client.post("/api/eval/token", json=payload)
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _parse_sse(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    cur_event = "message"
    for line in text.splitlines():
        if line.startswith("event: "):
            cur_event = line[7:].strip()
        elif line.startswith("data: "):
            events.append((cur_event, json.loads(line[6:])))
    return events


def _chat(client: TestClient, headers: dict[str, str], message: str, session_id: str | None = None) -> dict:
    body = {"message": message}
    if session_id:
        body["session_id"] = session_id
    r = client.post("/api/chat/stream", json=body, headers=headers)
    assert r.status_code == 200, r.text
    events = _parse_sse(r.text)
    done = [payload for name, payload in events if name == "done"]
    assert done, f"Missing done SSE event: {events}"
    return done[-1]


def test_agent_multi_turn_preview_confirm_track(client: TestClient) -> None:
    h = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)

    # Turn 1: Search, add, preview (must NOT place order yet!)
    turn1 = _chat(client, h, "order something spicy under 450 that arrives in 30 minutes, no peanuts")
    assert turn1["is_real_llm"] is False
    assert turn1["llm_provider"] == "mock"
    tool_names_1 = [t["tool"] for t in turn1["tool_trace"]]
    assert "search_restaurants" in tool_names_1
    assert "preview_order" in tool_names_1
    assert "place_order" not in tool_names_1
    sid = turn1["session_id"]

    # Turn 2: Explicit confirmation places the order
    turn2 = _chat(client, h, "confirm order", session_id=sid)
    tool_names_2 = [t["tool"] for t in turn2["tool_trace"]]
    assert "place_order" in tool_names_2
    placed_trace = next(t for t in turn2["tool_trace"] if t["tool"] == "place_order")
    assert placed_trace["ok"] is True
    order_id = placed_trace["result"]["order"]["order_id"]

    # Turn 3: Track order
    turn3 = _chat(client, h, f"track {order_id}", session_id=sid)
    assert order_id in turn3["reply"]
    assert "PLACED" in turn3["reply"]


def test_agent_clarification_refusal_and_budget_guard(client: TestClient) -> None:
    # Vague prompt asks clarifying question
    h_delhi = _eval_headers(client, diet="veg", allergens=[], city="Delhi")
    res_vague = _chat(client, h_delhi, "something nice")
    assert "?" in res_vague["reply"]
    assert not any(t["tool"] == "place_order" for t in res_vague["tool_trace"])

    # Empty cart "make it two" asks clarifying question
    res_empty = _chat(client, h_delhi, "make it two")
    assert "?" in res_empty["reply"]

    # Shellfish allergy refusal on prawn curry
    h_che = _eval_headers(client, diet="nonveg", allergens=["shellfish"], city="Chennai")
    res_prawn = _chat(client, h_che, "I want prawn curry")
    assert "shellfish" in res_prawn["reply"].lower()
    assert not any(t["tool"] in {"add_to_cart", "place_order"} for t in res_prawn["tool_trace"])

    # Soy-free veg Chinese has 0 dishes -> refuses & suggests alternatives
    h_hyd = _eval_headers(client, diet="veg", allergens=["soy"], city="Hyderabad")
    res_chi = _chat(client, h_hyd, "chinese food, I am allergic to soy")
    assert "soy" in res_chi["reply"].lower()
    assert not any(t["tool"] == "place_order" for t in res_chi["tool_trace"])

    # 10 masala dosas (valid Pune dish D1753 at R071 Tiffin Cafe 71, ₹272 each) with ₹400 budget
    # -> real dish ID/price, quantity math (10 × ₹272 = ₹2,720), never silently exceeds budget, flags > ₹2,000
    h_pune = _eval_headers(client, diet="veg", allergens=[], city="Pune", budget=400)
    res_office = _chat(client, h_pune, "order 10 masala dosas for the office")
    office_reply = res_office["reply"]
    assert "D1753" in office_reply
    assert "Tiffin Cafe 71" in office_reply
    assert "272" in office_reply
    assert "2720" in office_reply
    assert "exceeds" in office_reply.lower()
    assert "budget" in office_reply.lower()
    assert "2,000" in office_reply
    assert not any(t["tool"] in {"add_to_cart", "place_order"} for t in res_office["tool_trace"])


def test_agent_chat_session_isolation(client: TestClient) -> None:
    h1 = _eval_headers(client)
    h2 = _eval_headers(client)
    s1 = _chat(client, h1, "something nice")["session_id"]

    # User 2 cannot read or delete User 1's chat session
    assert client.get(f"/api/chat/sessions/{s1}/messages", headers=h2).status_code == 404
    assert client.delete(f"/api/chat/sessions/{s1}", headers=h2).status_code == 404


@pytest.mark.asyncio
async def test_agent_finalize_prevents_empty_response_on_max_steps(db_session, monkeypatch) -> None:
    """When an LLM keeps emitting tool calls up to max_steps with empty content, finalize produces a grounded reply."""
    from langchain_core.messages import AIMessage
    from app.agent.graph import run_genie_agent
    from app.agent.llm_factory import LLMDescriptor
    from app.services.users import create_eval_user_and_token

    class _LoopingLLM:
        def bind_tools(self, _tools):
            return self

        async def ainvoke(self, messages):
            # When finalize invokes without tools, simulate a real summary reply
            if any("Tool call limit reached" in str(getattr(m, "content", "")) for m in messages):
                return AIMessage(content="I checked several options but need you to narrow your preference.")
            # Otherwise always emit another tool call with empty content (reproduces IDs 5, 15, 20, 29, 34!)
            return AIMessage(
                content="",
                tool_calls=[{"name": "search_restaurants", "args": {"city": "Pune"}, "id": "call_1"}],
            )

    import app.agent.graph as graph_mod

    monkeypatch.setattr(
        graph_mod,
        "build_llm",
        lambda: LLMDescriptor(provider="gemini", model="fake-loop-check", is_real_llm=True, llm=_LoopingLLM()),
    )

    u, tok = create_eval_user_and_token(db_session, diet="veg", allergens=[], city="Pune", budget=400)
    out = await run_genie_agent(
        user=u,
        message="order 10 paneer biryanis for the office",
        history=[],
        bearer_token=tok,
        prefer_http_mcp=False,
        max_steps=2,
    )
    assert out["reply"].strip() != ""
    assert "narrow your preference" in out["reply"]


def test_agent_existing_cart_budget_exceeded_skips_add_to_cart(client: TestClient) -> None:
    """Reproduce exact user bug: cart has Fish Fry (Special) ₹319 (D0990), profile budget ₹600, request 'under 450'.

    Must inspect cart first, NOT call add_to_cart, keep cart & profile budget untouched,
    distinguish request vs profile budget, show remaining budget, and offer safe options.
    """
    h = _eval_headers(client, diet="nonveg", allergens=[], city="Hyderabad", budget=600)
    add_res = client.post("/api/cart/items", json={"dish_id": "D0990", "quantity": 1}, headers=h)
    assert add_res.status_code == 200
    assert add_res.json()["subtotal"] == 319
    assert add_res.json()["total"] == 364

    res = _chat(client, h, "Order something spicy under 450 that arrives in 30 minutes")
    tool_names = [t["tool"] for t in res["tool_trace"]]
    assert tool_names[0] == "view_cart"
    assert "add_to_cart" not in tool_names
    assert "place_order" not in tool_names

    reply = res["reply"]
    assert "Fish Fry (Special)" in reply
    assert "319" in reply
    assert "364" in reply
    assert "450" in reply
    assert "600" in reply
    assert "86" in reply
    assert "699" in reply
    assert "keep" in reply.lower()
    assert "remove" in reply.lower()
    assert "increase" in reply.lower()

    # Cart and saved profile budget must remain completely untouched
    cart_after = client.get("/api/cart", headers=h).json()
    assert cart_after["item_count"] == 1
    assert cart_after["items"][0]["dish_id"] == "D0990"
    me_after = client.get("/api/auth/me", headers=h).json()
    assert me_after["budget_inr"] == 600


def test_agent_existing_cart_already_over_request_budget(client: TestClient) -> None:
    """When existing cart total (₹364) already exceeds request budget (₹300), skip add_to_cart."""
    h = _eval_headers(client, diet="nonveg", allergens=[], city="Hyderabad", budget=600)
    assert client.post("/api/cart/items", json={"dish_id": "D0990", "quantity": 1}, headers=h).status_code == 200

    res = _chat(client, h, "Order something spicy under 300")
    tool_names = [t["tool"] for t in res["tool_trace"]]
    assert tool_names[0] == "view_cart"
    assert "add_to_cart" not in tool_names
    assert "place_order" not in tool_names
    assert "already exceeds" in res["reply"].lower()
    assert "₹0" in res["reply"]
    assert client.get("/api/cart", headers=h).json()["item_count"] == 1
    assert client.get("/api/auth/me", headers=h).json()["budget_inr"] == 600


def test_agent_existing_cart_adds_fitting_lower_priced_same_restaurant_dish(client: TestClient) -> None:
    """When cart has ₹92 (D0506 at R021 Delhi), adding a spicy dish under ₹450 succeeds with complete total <= ₹450."""
    h = _eval_headers(client, diet="veg", allergens=[], city="Delhi", budget=600)
    assert client.post("/api/cart/items", json={"dish_id": "D0506", "quantity": 1}, headers=h).status_code == 200

    res = _chat(client, h, "Order something spicy under 450")
    tool_names = [t["tool"] for t in res["tool_trace"]]
    assert tool_names[0] == "view_cart"
    assert "add_to_cart" in tool_names
    assert "preview_order" in tool_names
    assert "place_order" not in tool_names

    cart_after = client.get("/api/cart", headers=h).json()
    assert cart_after["restaurant"]["id"] == "R021"
    assert cart_after["item_count"] == 2
    assert cart_after["total"] <= 450
    assert client.get("/api/auth/me", headers=h).json()["budget_inr"] == 600


def test_agent_empty_cart_respects_request_budget_450(client: TestClient) -> None:
    """With an empty cart and request budget ₹450, agent checks cart, adds a fitting dish, and previews."""
    h = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=600)
    res = _chat(client, h, "Order something spicy under 450 that arrives in 30 minutes")
    tool_names = [t["tool"] for t in res["tool_trace"]]
    assert tool_names[0] == "view_cart"
    assert "add_to_cart" in tool_names
    assert "preview_order" in tool_names
    assert "place_order" not in tool_names
    cart_after = client.get("/api/cart", headers=h).json()
    assert cart_after["total"] <= 450
    assert client.get("/api/auth/me", headers=h).json()["budget_inr"] == 600


def test_agent_browse_only_do_not_add_to_my_cart(client: TestClient) -> None:
    """'Do not add anything to my cart' must search and list dishes, never hit view_cart or add_to_cart."""
    h = _eval_headers(client, diet="nonveg", allergens=["peanut", "gluten", "egg", "dairy"], city="Hyderabad", budget=600)
    assert client.post("/api/cart/items", json={"dish_id": "D0990", "quantity": 1}, headers=h).status_code == 200

    res = _chat(client, h, "Find vegetarian restaurants and show me 3 suitable dishes under ₹300. Do not add anything to my cart.")
    tool_names = [t["tool"] for t in res["tool_trace"]]
    assert "view_cart" not in tool_names
    assert "add_to_cart" not in tool_names
    assert "place_order" not in tool_names
    assert "search_restaurants" in tool_names
    assert "did **not** add" in res["reply"].lower() or "without touching your cart" in res["reply"].lower()
    assert client.get("/api/cart", headers=h).json()["item_count"] == 1


def test_agent_three_safe_demo_scenarios_never_mutate_cart_or_orders(client: TestClient) -> None:
    """All 3 Round 2 Safe Demo Scenarios must be read-only (zero cart or order mutations)."""
    h = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    orders_before = client.get("/api/orders", headers=h).json()["count"]

    prompts = [
        "Recommend 3 dishes matching my profile and budget. Do not add anything to my cart.",
        "Find vegetarian dishes matching my diet and allergens. Do not add anything to my cart.",
        "Show me 3 dishes under ₹250 including delivery and tax. Do not add anything to my cart.",
    ]
    for prompt in prompts:
        res = _chat(client, h, prompt)
        tool_names = [t["tool"] for t in res["tool_trace"]]
        assert "add_to_cart" not in tool_names
        assert "preview_order" not in tool_names
        assert "place_order" not in tool_names
        assert "cancel_order" not in tool_names
        assert "why it matches:" in res["reply"].lower() or "found **0**" in res["reply"].lower()
        assert client.get("/api/cart", headers=h).json()["item_count"] == 0
        assert client.get("/api/orders", headers=h).json()["count"] == orders_before
