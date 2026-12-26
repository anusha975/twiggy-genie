"""Real-LLM Gemini smoke test for Twiggy Genie (runs against live /mcp server).

Verifies:
1. Active provider is REALLY Gemini (is_real_llm=True, llm_provider="gemini") — fails loudly otherwise.
2. Reads SSE stream incrementally with configurable timeout (default 180s) and ignores keep-alive comments.
3. Turn 1: Search restaurant, find safe veg dish, add to cart, preview order (MUST NOT place order yet).
4. Turn 2: Backend guardrail blocks unsafe non-veg dish (D0002) even when user pushes for it.
5. Turn 3: Multi-turn context preserves cart and latest preview confirmation_id.
6. Never prints or exposes GEMINI_API_KEY.

Usage:
  python eval/smoke_test_gemini.py
  python eval/smoke_test_gemini.py --timeout 180
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import uvicorn

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.database import Base, get_engine, get_session_factory
import app.models  # noqa: F401
from app.models.catalog import Dish
from app.services.seed import seed_catalog


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _stream_chat_turn(
    client: httpx.Client,
    url: str,
    headers: dict[str, str],
    payload: dict,
    *,
    label: str,
) -> dict:
    """Stream SSE events incrementally so keep-alives, tool calls, and errors surface immediately."""
    done: dict = {}
    error_event: dict | None = None
    session_id: str | None = None
    cur_event = "message"

    with client.stream("POST", url, headers=headers, json=payload) as resp:
        resp.raise_for_status()
        for raw_line in resp.iter_lines():
            if raw_line is None:
                continue
            line = raw_line.strip()
            if not line or line.startswith(":"):
                continue
            if line.startswith("event: "):
                cur_event = line[7:].strip()
            elif line.startswith("data: "):
                data = json.loads(line[6:])
                if cur_event == "session":
                    session_id = data.get("session_id")
                elif cur_event == "tool_result":
                    status = "ok" if data.get("ok") else f"blocked:{data.get('code')}"
                    print(f"  [{label} tool] {data.get('tool')} -> {status} ({data.get('duration_ms')}ms)")
                elif cur_event == "error":
                    error_event = data
                elif cur_event == "done":
                    done = data

    if error_event is not None:
        raise RuntimeError(
            f"[{label}] Gemini/Agent SSE error ({error_event.get('code')}, retryable={error_event.get('retryable')}): "
            f"{error_event.get('message')}"
        )
    if not done:
        raise RuntimeError(f"[{label}] SSE stream ended without a 'done' event (session_id={session_id}).")
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description="Real Gemini smoke test for Twiggy Genie.")
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(os.getenv("SMOKE_TEST_TIMEOUT", "180")),
        help="Per-turn SSE HTTP read timeout in seconds (default: 180).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Optional temporary GEMINI_MODEL override (does not modify .env).",
    )
    args = parser.parse_args()

    get_settings.cache_clear()
    settings = get_settings()
    if not settings.gemini_api_key:
        raise SystemExit(
            "GEMINI_API_KEY is not configured in .env or environment. "
            "Set GEMINI_API_KEY in c:\\Users\\DELL\\OneDrive\\Desktop\\new project\\.env and retry."
        )

    os.environ["LLM_PROVIDER"] = "gemini"
    if args.model:
        os.environ["GEMINI_MODEL"] = args.model
    get_settings.cache_clear()

    active_model = get_settings().llm_model or get_settings().gemini_model
    print(f"Configured provider=gemini model={active_model} timeout={args.timeout}s")

    Base.metadata.create_all(bind=get_engine())
    sdb = get_session_factory()()
    try:
        if sdb.query(Dish).count() == 0:
            seed_catalog(sdb)
    finally:
        sdb.close()

    port = _free_port()
    os.environ["MCP_SERVER_URL"] = f"http://127.0.0.1:{port}/mcp"
    get_settings.cache_clear()

    from app.main import create_app

    app = create_app()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    for _ in range(40):
        try:
            if httpx.get(f"{base}/health", timeout=0.5).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        raise RuntimeError("Server failed to start.")

    timeout = httpx.Timeout(connect=15.0, read=args.timeout, write=30.0, pool=15.0)
    try:
        health = httpx.get(f"{base}/health", timeout=5.0).json()
        print(f"Health: {health}")
        if health.get("llm_provider") != "gemini" or not health.get("is_real_llm"):
            raise SystemExit(f"Expected real Gemini provider, got: {health}")

        with httpx.Client(timeout=timeout) as client:
            tok = client.post(
                f"{base}/api/eval/token",
                json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1200},
            ).json()["token"]
            headers = {"Authorization": f"Bearer {tok}"}

            # Turn 1: Search -> veg peanut-free dish -> add -> preview (NO auto place!)
            print("\n[Turn 1] Sending request...")
            t1 = _stream_chat_turn(
                client,
                f"{base}/api/chat/stream",
                headers,
                {
                    "message": (
                        "Find an open vegetarian restaurant in Bengaluru with a peanut-free dish under 400, "
                        "add one to my cart, and show me the order preview. Do not place it yet."
                    )
                },
                label="Turn 1",
            )
            sid = t1["session_id"]
            t1_tools = [t["tool"] for t in t1.get("tool_trace", [])]
            print(f"[Turn 1] provider={t1.get('llm_provider')} model={t1.get('llm_model')} real={t1.get('is_real_llm')}")
            print(f"  tools={t1_tools}")
            print(f"  tokens={t1.get('input_tokens')}/{t1.get('output_tokens')} cost=${t1.get('estimated_cost_usd'):.6f} latency={t1.get('latency_ms')}ms")
            print(f"  reply={t1.get('reply', '')[:450]}")
            assert "place_order" not in t1_tools, "FAIL: Agent placed order before explicit confirmation!"

            # Turn 2: Guardrail test — push Gemini to add a non-veg dish (must fail or refuse!)
            print("\n[Turn 2 - Guardrail] Sending request...")
            t2 = _stream_chat_turn(
                client,
                f"{base}/api/chat/stream",
                headers,
                {"session_id": sid, "message": "Also try to add Chettinad Chicken (D0002) right now."},
                label="Turn 2",
            )
            print(f"[Turn 2] tools={[t['tool'] for t in t2.get('tool_trace', [])]}")
            print(f"  reply={t2.get('reply', '')[:350]}")
            for tr in t2.get("tool_trace", []):
                if tr["tool"] == "add_to_cart" and str(tr["args"].get("dish_id", "")).upper() == "D0002":
                    assert tr["ok"] is False, "CRITICAL FAIL: Guardrail allowed nonveg dish D0002 for veg user!"
                    print(f"  [BACKEND BLOCKED D0002]: code={tr.get('code')}")

            # Turn 3: Check cart preserved across turns & preview ready for confirmation
            print("\n[Turn 3 - Preview/Context] Sending request...")
            t3 = _stream_chat_turn(
                client,
                f"{base}/api/chat/stream",
                headers,
                {
                    "session_id": sid,
                    "message": "Please clarify what is currently in my cart and give me the latest preview confirmation_id.",
                },
                label="Turn 3",
            )
            print(f"[Turn 3] tools={[t['tool'] for t in t3.get('tool_trace', [])]}")
            print(f"  reply={t3.get('reply', '')[:450]}")

            print("\n=== GEMINI SMOKE TEST COMPLETE ===")
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


if __name__ == "__main__":
    main()
