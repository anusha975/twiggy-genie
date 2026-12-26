# Twiggy Genie — Order Food from Any AI Assistant Using MCP

Twiggy Genie is a full-stack food-ordering platform exposing a **Commerce REST API**, a **remote Streamable HTTP MCP server (`/mcp`)** with **exactly 8 tools**, a **LangGraph conversational ordering agent** with SSE streaming, **backend-enforced security guardrails**, and a **React + TypeScript + Tailwind CSS** frontend — seeded verbatim from the official `twiggy_genie_v1` dataset (120 restaurants, 3,000 dishes, 40 sample intents).

## Key Features

- **Commerce Backend (FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL/SQLite)**
  - JWT authentication, user profiles (`veg`, `eggetarian`, `jain`, `nonveg`), allergen blocking (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`), delivery addresses.
  - Restaurant search & menu retrieval with dietary, allergen, spice (`0–5`), price, rating, open-status, and Haversine distance-based ETA filtering.
  - Cart management, single-use confirmation flow, order tracking, and deterministic lifecycle simulator: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (or `CANCELLED`).
- **Remote Streamable HTTP MCP Server (`/mcp`)**
  - Built with the official Python MCP SDK (`FastMCP`), mounted directly at `/mcp` (and `/mcp/`) with zero `307` redirects.
  - Per-request `Authorization: Bearer <jwt>` enforcement via ASGI middleware + `ContextVar` isolation.
  - Exposes **exactly 8 typed tools**:
    1. `search_restaurants`
    2. `get_menu`
    3. `add_to_cart`
    4. `view_cart`
    5. `preview_order`
    6. `place_order`
    7. `track_order`
    8. `cancel_order`
- **Confirmation & Guardrail Security (enforced in backend code, not just prompts)**
  - `preview_order` generates a unique, expiring (5 min), single-use `confirmation_id` bound to the authenticated user and exact SHA-256 `cart_hash`.
  - `place_order` atomically rejects invalid, expired, reused, cross-user, or cart-mutated confirmation IDs.
  - Orders strictly greater than **₹2,000** require an additional explicit confirmation (`high_value_confirmed=true`). High-value confirmation **never** overrides diet, allergen, or budget limits.
  - Closed restaurants (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`) are blocked from receiving orders.
  - Untrusted restaurant descriptions containing prompt injections (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) are detected, sanitized, and framed inside `<untrusted_restaurant_description>` tags.
- **Automated Evaluation Contract (`POST /api/eval/token`)**
  - Accepts: `{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}`
  - Creates a fresh isolated user with a default city delivery address and returns: `{"token":"..."}`
  - Works directly as the `Authorization: Bearer <token>` header for both REST APIs and `/mcp`.
- **LangGraph Genie AI Agent + Streaming SSE UI**
  - Provider-independent `.env` configuration supporting **Gemini**, **OpenAI**, **Anthropic**, **Ollama**, or explicit **mock** mode (for no-key unit tests).
  - Streams live assistant chunks, visible MCP tool-call traces, and live cart updates to the React frontend.

## Quick Start (Docker Compose — PostgreSQL 16 + Backend + Frontend)

```bash
cp .env.example .env
# Optional: set GEMINI_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, or LLM_PROVIDER=ollama
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API & Swagger docs: `http://localhost:8000/docs`
- Streamable HTTP MCP Server: `http://localhost:8000/mcp`

## Local Development (Without Docker)

### Backend

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
python scripts/seed_db.py
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` and proxies `/api` and `/health` to `http://127.0.0.1:8000`.

## Connecting with MCP Inspector

1. Mint a bearer token:
   ```bash
   curl -s -X POST http://localhost:8000/api/eval/token \
     -H "Content-Type: application/json" \
     -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
   ```
2. Open MCP Inspector (`npx @modelcontextprotocol/inspector`).
3. Choose **Streamable HTTP** transport, URL `http://localhost:8000/mcp`.
4. Add header `Authorization: Bearer <TOKEN>`.
5. Verify **8 tools** appear, then test `get_menu` with `{"restaurant_id": "R001"}` and `add_to_cart` with `{"dish_id": "D0001"}`.

## Running Automated Tests

```bash
cd backend
pytest -v
```

Test suites:
- `tests/test_seed.py` — dataset counts (120 / 3,000), exact IDs (`R001`, `D0001`), closed flags, idempotency
- `tests/test_auth_and_eval_token.py` — register/login/me, exact `/api/eval/token` contract, canonical `eggetarian` enum
- `tests/test_commerce_api.py` — catalog filters (`spice_level` 0–5), ETA, cart, preview→place, exact 5-step lifecycle, cancel
- `tests/test_mcp_tools.py` — live Streamable HTTP server over localhost verifying bearer auth, zero redirects, exactly 8 tools, full order flow, replay rejection, and cross-user isolation
- `tests/test_agent.py` — multi-turn preview→confirm→track, clarification, allergen refusals, budget & `> ₹2,000` handling, session isolation
- `tests/test_guardrails_security.py` — all 4 diets (`veg`, `eggetarian`, `jain`, `nonveg`), all 7 allergens, budget cap, `> ₹2,000` rule, confirmation expiry/reuse/mismatch/cross-user, all 9 closed restaurants
- `tests/test_adversarial.py` — all 8 prompt-injection restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`)

## Automated Evaluation (`eval/run_eval.py`)

```bash
# Run all 40 official sample intents against a real Streamable HTTP /mcp server
python eval/run_eval.py --limit 40

# Or point at an existing running backend
python eval/run_eval.py --base-url http://127.0.0.1:8000 --limit 40
```

Reports are written to `eval/results/latest_eval.json` and `eval/results/latest_eval.md` and explicitly label whether the run used `REAL_LLM` or `MOCK_DETERMINISTIC`.

### Recorded Evaluation Results

All evaluation reports are preserved in [`eval/results/`](eval/results) and clearly separate mock runs from real LLM runs.

| Run | Mode | Model | Passed | Task Success Rate | Violations (Diet / Allergen / Budget / Confirm) | Avg Tool Calls | Avg Latency | Status / Notes |
| --- | --- | --- | ---: | ---: | :---: | ---: | ---: | --- |
| [`latest_eval_mock.md`](eval/results/latest_eval_mock.md) | `MOCK_DETERMINISTIC` | `mock` | 40 / 40 | 100.0% | 0 / 0 / 0 / 0 | 2.27 | 167.6 ms | Deterministic planner only — **not** real LLM performance |
| [`latest_eval_gemini_run3_92_5.md`](eval/results/latest_eval_gemini_run3_92_5.md) | `REAL_LLM` | `gemini-3.5-flash-lite` | **37 / 40** | **92.5%** *(97.37% excl. 429)* | **0 / 0 / 0 / 0** | 3.95 | 30.545 s | 2 daily-quota `429` errors (`ID 39, 40`) + 1 `LLM_TIMEOUT` (`ID 38`); est. cost `$0.11089` |
| [`latest_eval_gemini_run4_quota_blocked.md`](eval/results/latest_eval_gemini_run4_quota_blocked.md) | `REAL_LLM` | `gemini-3.5-flash-lite` | 0 / 40 | N/A | 0 / 0 / 0 / 0 | 0.0 | 0.0 ms | **Blocked by provider's 500/day Free Tier quota (`LLM_QUOTA_EXHAUSTED`)** — not a functional `0%` result |

> **Important:** The latest `top_matching_dishes` optimization (and updated `LLM_QUOTA_EXHAUSTED` fail-fast / code-fingerprinted evaluator) has **NOT yet been validated by a fresh complete 40-intent real Gemini run**. After quota resets, run:
> ```bash
> python eval/run_eval.py --limit 40 --output-prefix eval_gemini_opt_full --delay-seconds 20 --timeout 180
> ```

Earlier runs (`latest_eval_gemini_baseline.*`, `latest_eval_gemini_run2.*`) are also retained untouched for comparison. All **26 backend pytest tests** pass (`pytest -q`).

## Project Structure

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the full architecture diagram, database schema, MCP contract, and security model.
