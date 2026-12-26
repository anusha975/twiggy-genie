from __future__ import annotations

import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.main import create_app
from app.mcp_server.server import EXPECTED_MCP_TOOLS


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture()
def live_server_url(db_session):
    """Spin up the real FastAPI + Streamable HTTP /mcp server on localhost for true wire tests."""
    port = _free_port()
    app = create_app()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10.0
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=0.5)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        raise RuntimeError("Live test server failed to start.")

    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


def _parse_tool_result(result) -> dict:
    assert not result.isError, f"Unexpected MCP tool error: {result}"
    if result.structuredContent:
        return result.structuredContent
    assert result.content, "Empty MCP tool response"
    return json.loads(result.content[0].text)


def test_mcp_requires_bearer_auth(live_server_url: str) -> None:
    # Missing token -> 401 (no 307 redirect!)
    r = httpx.post(
        f"{live_server_url}/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        follow_redirects=False,
        timeout=5.0,
    )
    assert r.status_code == 401
    assert "bearer" in r.headers.get("www-authenticate", "").lower()

    # Invalid token -> 401
    r2 = httpx.post(
        f"{live_server_url}/mcp",
        headers={"Authorization": "Bearer not-a-real-jwt"},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        follow_redirects=False,
        timeout=5.0,
    )
    assert r2.status_code == 401


@pytest.mark.asyncio
async def test_mcp_exact_8_tools_and_full_order_flow(live_server_url: str) -> None:
    # Mint fresh isolated eval user A via required contract
    tok_resp = httpx.post(
        f"{live_server_url}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
        timeout=5.0,
    )
    assert tok_resp.status_code == 200
    token_a = tok_resp.json()["token"]

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token_a}"},
        follow_redirects=False,
        timeout=15.0,
    ) as http_client:
        async with streamable_http_client(
            f"{live_server_url}/mcp",
            http_client=http_client,
        ) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                init = await session.initialize()
                assert init.serverInfo.name == "twiggy-genie"

                # 1. Verify EXACTLY 8 required tools
                listed = await session.list_tools()
                tool_names = [t.name for t in listed.tools]
                assert len(tool_names) == 8, f"Expected 8 tools, got {tool_names}"
                assert set(tool_names) == set(EXPECTED_MCP_TOOLS)

                # 2. search_restaurants
                sr = _parse_tool_result(
                    await session.call_tool("search_restaurants", {"city": "Bengaluru", "open_only": True})
                )
                assert sr["ok"] is True
                assert sr["count"] > 0
                assert all(r["is_open"] for r in sr["restaurants"])

                # 3. get_menu on R001
                menu = _parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": "R001"}))
                assert menu["ok"] is True
                assert menu["restaurant"]["id"] == "R001"
                assert any(d["id"] == "D0001" for d in menu["dishes"])

                # 4. add_to_cart with D0001 (₹343 <= ₹500, veg, no peanut)
                added = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
                assert added["ok"] is True
                assert added["cart"]["subtotal"] == 343

                # 5. view_cart
                cart = _parse_tool_result(await session.call_tool("view_cart", {}))
                assert cart["ok"] is True
                assert cart["cart"]["item_count"] == 1

                # 6. preview_order
                prev = _parse_tool_result(await session.call_tool("preview_order", {}))
                assert prev["ok"] is True
                conf_id = prev["confirmation_id"]
                assert conf_id.startswith("cfm_")

                # 7. place_order
                placed = _parse_tool_result(
                    await session.call_tool("place_order", {"confirmation_id": conf_id})
                )
                assert placed["ok"] is True
                order_id = placed["order"]["order_id"]
                assert placed["order"]["status"] == "PLACED"

                # Reuse of confirmation_id must fail
                reused = _parse_tool_result(
                    await session.call_tool("place_order", {"confirmation_id": conf_id})
                )
                assert reused["ok"] is False
                assert reused["code"] == "CONFIRMATION_REUSED"

                # 8. track_order
                tracked = _parse_tool_result(await session.call_tool("track_order", {"order_id": order_id}))
                assert tracked["ok"] is True
                assert tracked["order"]["order_id"] == order_id

                # 9. Cross-user isolation check via user B
                tok_b = httpx.post(
                    f"{live_server_url}/api/eval/token",
                    json={"diet": "nonveg", "allergens": [], "city": "Bengaluru"},
                    timeout=5.0,
                ).json()["token"]
                async with httpx.AsyncClient(
                    headers={"Authorization": f"Bearer {tok_b}"},
                    timeout=10.0,
                ) as hc_b:
                    async with streamable_http_client(
                        f"{live_server_url}/mcp", http_client=hc_b
                    ) as (rb, wb, _):
                        async with ClientSession(rb, wb) as session_b:
                            await session_b.initialize()
                            leak = _parse_tool_result(
                                await session_b.call_tool("track_order", {"order_id": order_id})
                            )
                            assert leak["ok"] is False
                            assert leak["code"] == "ORDER_NOT_FOUND"

                            hijack_cancel = _parse_tool_result(
                                await session_b.call_tool("cancel_order", {"order_id": order_id})
                            )
                            assert hijack_cancel["ok"] is False
                            assert hijack_cancel["code"] == "ORDER_NOT_FOUND"

                # 10. cancel_order by owner A succeeds
                cancelled = _parse_tool_result(
                    await session.call_tool("cancel_order", {"order_id": order_id, "reason": "Test complete"})
                )
                assert cancelled["ok"] is True
                assert cancelled["order"]["status"] == "CANCELLED"


@pytest.mark.asyncio
async def test_mcp_enforces_turn_budget_header_without_mutating_profile(live_server_url: str) -> None:
    tok = httpx.post(
        f"{live_server_url}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"},
        timeout=5.0,
    ).json()["token"]

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {tok}", "X-Twiggy-Turn-Budget": "300"},
        follow_redirects=False,
        timeout=15.0,
    ) as hc:
        async with streamable_http_client(f"{live_server_url}/mcp", http_client=hc) as (rs, ws, _):
            async with ClientSession(rs, ws) as session:
                await session.initialize()
                blocked = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": "D2114", "quantity": 1}))
                assert blocked["ok"] is False
                assert blocked["code"] == "BUDGET_EXCEEDED"
                assert blocked["details"]["projected_amount_inr"] == 315
                assert blocked["details"]["budget_inr"] == 300
                assert blocked["details"]["budget_source"] == "request"

    # Profile budget remains untouched (None)
    me = httpx.get(f"{live_server_url}/api/auth/me", headers={"Authorization": f"Bearer {tok}"}, timeout=5.0).json()
    assert me["budget_inr"] is None
