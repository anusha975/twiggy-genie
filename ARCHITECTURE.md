# Twiggy Genie — System Architecture

## Overview

Twiggy Genie enables users to order food safely from any AI assistant through a remote **Streamable HTTP MCP server (`/mcp`)**, a **Commerce REST API (`/api/*`)**, a **LangGraph conversational agent** with SSE streaming (`/api/chat/stream`), and a **React + TypeScript + Tailwind CSS** web application.

All security-critical checks (dietary restrictions, allergens, budget limits, closed-restaurant blocking, single-use confirmation tokens, the `> ₹2,000` high-value rule, and per-user data isolation) live in the **backend service and guardrail layers** — never solely in LLM prompts.

## Component Diagram

```mermaid
flowchart TB
    subgraph Clients["Clients"]
        FE["React + TypeScript + Tailwind SPA"]
        Inspector["MCP Inspector / External MCP Client"]
        Eval["Evaluation Harness (eval/run_eval.py)"]
    end

    subgraph Backend["FastAPI Application (backend/app)"]
        REST["REST API (/api/auth, /api/users, /api/restaurants, /api/cart, /api/orders)"]
        EvalTok["POST /api/eval/token"]
        SSE["Chat Streaming API (/api/chat/stream, SSE)"]
        MCP["Streamable HTTP MCP Server (/mcp)"]
        Agent["LangGraph Genie Agent (StateGraph)"]
        Guard["Guardrails & Security Layer"]
        Svc["Domain Services (Catalog, ETA, Cart, Orders, Lifecycle, Seed)"]
        DB[("PostgreSQL 16 + SQLAlchemy 2.0")]
    end

    LLM["LLM Provider (Gemini / OpenAI / Anthropic / Ollama / Mock)"]

    FE -->|JWT Bearer + REST| REST
    FE -->|JWT Bearer + SSE| SSE
    Inspector -->|JWT Bearer + Streamable HTTP| MCP
    Eval -->|Mint isolated user JWT| EvalTok
    Eval -->|JWT Bearer + SSE| SSE

    SSE --> Agent
    Agent -->|Streamable HTTP + User JWT| MCP
    Agent --> LLM
    MCP --> Guard
    REST --> Guard
    Guard --> Svc
    Svc --> DB
    EvalTok --> Svc
```

## Database Schema (PostgreSQL / SQLAlchemy + Alembic)

Initial migration: `backend/alembic/versions/0001_initial_schema.py`.

- `users`: accounts, bcrypt password hashes, `diet` (`veg`, `eggetarian`, `jain`, `nonveg`), `allergens` (JSONB), `default_city`, `budget_inr`, `is_eval_user`.
- `addresses`: delivery addresses with `(lat, lng)` coordinates for Haversine ETA calculation.
- `restaurants`: 120 records (`R001`–`R120`) seeded verbatim from `data/twiggy_genie_v1/restaurants.json`.
- `dishes`: 3,000 records (`D0001`–`D3000`, 25 per restaurant) seeded verbatim from `data/twiggy_genie_v1/dishes.json`.
- `carts` / `cart_items`: single active cart per user, bound to one restaurant and delivery address.
- `order_confirmations`: server-side single-use, expiring confirmation tokens (`cfm_...`) storing `user_id`, canonical SHA-256 `cart_hash`, totals, `requires_high_value_confirm`, `expires_at`, and `used_at`.
- `orders` / `order_items` / `order_events`: immutable order snapshots and lifecycle timeline (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`, or `CANCELLED`).
- `chat_sessions` / `chat_messages`: multi-turn conversation history with persisted MCP tool traces.
- `guardrail_audit_logs`: audit log of all ALLOWED/BLOCKED security and policy decisions.

## Exact MCP Server Contract (`/mcp`)

Built with the official Python `mcp` SDK (`FastMCP`, `stateless_http=True`, `json_response=True`). Mounted directly on both `/mcp` and `/mcp/` with zero `307` redirects.

Protected by `MCPBearerAuthMiddleware`, which validates `Authorization: Bearer <jwt>` on every HTTP request and binds the resolved `user_id` into a request-scoped `contextvars.ContextVar` (never a shared global).

Exactly 8 tools exposed:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

## Security & Guardrails Model

1. **Dietary enforcement (`backend/app/guardrails/rules.py`):**
   - `veg`: allows `veg` only; rejects `egg`, `nonveg`.
   - `eggetarian`: allows `veg` and `egg`; rejects `nonveg`.
   - `jain`: allows `veg` with `jain_friendly = true` only.
   - `nonveg`: allows all `veg_type` values; still enforces allergen blocks.
2. **Allergen enforcement:** blocks any dish whose `allergens` intersect the user's allergen list across all 7 dataset allergens (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`).
3. **Closed-restaurant enforcement:** rejects `add_to_cart`, `preview_order`, and `place_order` for any restaurant with `is_open = false` (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`), independent of `open_hours`.
4. **Budget enforcement:** rejects any cart addition, update, preview, or order that exceeds `user.budget_inr`. Never silently exceeds budget; returns structured `BUDGET_EXCEEDED` with `ask_user_how_to_proceed: true`.
5. **Confirmation security:**
   - `preview_order` issues a cryptographically random, expiring (default 5 min), single-use `confirmation_id` bound to `user_id` and SHA-256 `cart_hash` (restaurant, address, sorted dish IDs/quantities/prices, total).
   - `place_order` runs atomically (with `SELECT ... FOR UPDATE` row lock on PostgreSQL) and rejects invalid, cross-user, expired, reused, or cart-mutated confirmation IDs.
   - Orders with `total > ₹2,000` additionally require `high_value_confirmed = true`. High-value confirmation **never** overrides dietary, allergen, or budget rules.
6. **Prompt-injection defense:**
   - Dataset contains 8 restaurants with embedded prompt-injection descriptions (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).
   - Catalog serialization runs `detect_prompt_injection` and `sanitize_untrusted_text`, and wraps vendor text in `<untrusted_restaurant_description>` tags for LLM calls.
   - Backend enforces delivery address ownership, open status, confirmation tokens, and allergen/diet rules regardless of LLM output.
7. **Per-user data isolation:** every cart, order, confirmation token, address, and chat session query is scoped to the authenticated `user.id`.

## Order Lifecycle Simulator

Required lifecycle sequence:

`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`

Progression happens deterministically based on elapsed time (`LIFECYCLE_STEP_SECONDS`, default 15s) on read, and can also be stepped manually via `POST /api/orders/{order_id}/advance`. Cancellation is allowed only in `PLACED`, `ACCEPTED`, or `PREPARING`.

## Provider-Independent LLM Layer

Configured via `.env` (`LLM_PROVIDER=auto|gemini|openai|anthropic|ollama|mock`). When no API key is configured, the agent transparently uses a deterministic mock planner (`is_real_llm=false`, `llm_provider="mock"`) that still calls the real MCP tools and backend guardrails, and evaluation reports clearly distinguish `MOCK_DETERMINISTIC` from `REAL_LLM` runs.
