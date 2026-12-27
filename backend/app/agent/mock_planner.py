from __future__ import annotations

import re
from typing import Any

from app.agent.mcp_tool_bridge import MCPToolExecutor
from app.guardrails.rules import extract_request_budget_inr
from app.models.user import User
from app.services.cart import compute_totals

_PRICE_RE = re.compile(r"(?:under|below|within|max|<=?)\s*₹?\s*(\d{2,5})", re.I)
_ETA_RE = re.compile(r"(?:in|within|under)\s*(\d{1,3})\s*(?:min|mins|minutes)", re.I)
_ORDER_ID_RE = re.compile(r"\b(ORD-[A-Z0-9]{6,12})\b", re.I)
_RESTAURANT_ID_RE = re.compile(r"\b(R\d{3})\b", re.I)
_RESTAURANT_NAME_RE = re.compile(
    r"\b(?:order\s+from|show\s+me|menu\s+(?:of|for)|from)\s+([A-Za-z][A-Za-z0-9 &'-]{2,40}?)(?:\s*[,.!?]|\s+please|\s+whatever|\s*$)",
    re.I,
)
_QTY_WORD_MAP = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def _max_additional_subtotal(existing_subtotal: int, effective_budget: int) -> int:
    """Return the largest extra subtotal >= 0 keeping complete total <= effective_budget, or -1 if already over."""
    _, _, current_total = compute_totals(existing_subtotal)
    if current_total > effective_budget:
        return -1
    lo, hi = 0, max(0, effective_budget - existing_subtotal)
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        _, _, tot = compute_totals(existing_subtotal + mid)
        if tot <= effective_budget:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def _format_budget_context(
    *,
    request_budget: int | None,
    profile_budget: int | None,
    effective_budget: int | None,
) -> str:
    parts: list[str] = []
    if request_budget is not None:
        parts.append(f"Request budget: **₹{request_budget}**")
    if profile_budget is not None:
        parts.append(f"Saved profile budget: **₹{profile_budget}**")
    if effective_budget is not None:
        parts.append(f"Active (stricter) limit: **₹{effective_budget}**")
    return " · ".join(parts)


def _format_cart_budget_options() -> str:
    return (
        "How would you like to proceed? (I will **not** modify your cart or profile budget without your permission.)\n"
        "- **Keep** your existing cart unchanged\n"
        "- **Remove** an existing item (only if you explicitly confirm)\n"
        "- **Increase** your request budget (only if you explicitly confirm)"
    )


def _extract_quantity(text: str) -> int:
    m = re.search(r"\b(\d{1,2})\s+(?:[a-z]+\s+){0,2}(?:biryani|dosa|curry|rice|bowl|roll|thali|paneer|chicken|order|plates|meals)s?\b", text, re.I)
    if m:
        return int(m.group(1))
    if re.search(r"\bfor two\b|\bmake it two\b", text, re.I):
        return 2
    for word, val in _QTY_WORD_MAP.items():
        if re.search(rf"\b{word}\s+(?:[a-z]+\s+){{0,2}}(?:biryani|dosa|curry|rice|paneer|chicken)s?\b", text, re.I):
            return val
    return 1


def _find_pending_preview(history: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Look back in persisted assistant tool traces for the most recent unused preview_order."""
    for msg in reversed(history):
        if msg.get("role") != "assistant":
            continue
        traces = msg.get("tool_calls_json") or []
        for t in reversed(traces):
            if t.get("tool") == "place_order" and t.get("ok"):
                return None
            if t.get("tool") == "preview_order" and t.get("ok"):
                res = t.get("result") or {}
                if res.get("confirmation_id"):
                    return res
    return None


def _has_high_value_approval(text: str) -> bool:
    t = text.lower()
    return any(
        phrase in t
        for phrase in [
            "approve high",
            "confirm high",
            "yes above 2000",
            "yes, i approve",
            "i approve the order above",
            "confirm both",
            "high value confirmed",
            "proceed above 2000",
            "yes confirm",
        ]
    )


async def run_mock_agent_turn(
    *,
    user: User,
    message: str,
    history: list[dict[str, Any]],
    executor: MCPToolExecutor,
) -> str:
    """Deterministic test/offline planner driving REAL MCP tools & backend guardrails.

    NOTE: Explicitly marked as mock mode (is_real_llm=False) so mock evaluations are
    never confused with real LLM evaluations.
    """
    text = message.strip()
    low = text.lower()
    allergens = set(a.lower() for a in (user.allergens or []))

    # 1. Track order
    if "track" in low or ("status" in low and "ord-" in low):
        m = _ORDER_ID_RE.search(text)
        if not m:
            return "Please share your order ID (for example `ORD-1234ABCD`) and I will check its live status."
        res = await executor.call("track_order", {"order_id": m.group(1).upper()})
        if not res.get("ok"):
            return f"I couldn't track `{m.group(1).upper()}`: {res.get('message')}"
        o = res["order"]
        return (
            f"Order `{o['order_id']}` from **{o['restaurant_name']}** is currently **{o['status']}** "
            f"(Total: ₹{o['total']}, ETA: {o['eta_minutes']} min)."
        )

    # 2. Cancel order
    if "cancel" in low and "ord-" in low:
        m = _ORDER_ID_RE.search(text)
        if not m:
            return "Please provide the order ID you would like to cancel."
        res = await executor.call("cancel_order", {"order_id": m.group(1).upper(), "reason": "User requested via chat"})
        if not res.get("ok"):
            return f"Couldn't cancel `{m.group(1).upper()}`: {res.get('message')}"
        return f"Order `{res['order']['order_id']}` has been **CANCELLED**."

    # 3. View cart (ignore negation/browse-only sentences like "do not add anything to my cart")
    is_browse_only = bool(
        re.search(
            r"\b(?:do\s+not|don'?t|dont)\s+add\b|\bwithout\s+adding\b|\bjust\s+show\b|\bonly\s+show\b",
            low,
        )
    )
    if not is_browse_only and re.search(
        r"\b(view|show)\s+(?:my\s+)?cart\b|\bwhat(?:'s| is)\s+in\s+my\s+cart\b|^\s*my\s+cart\s*[.?!]?\s*$",
        low,
    ):
        res = await executor.call("view_cart", {})
        c = res.get("cart", {})
        if not c.get("items"):
            return "Your cart is currently empty. Tell me what you'd like to eat!"
        lines = [f"- {i['quantity']}× {i['dish_name']} (₹{i['line_total']})" for i in c["items"]]
        return (
            f"Your cart from **{c['restaurant']['name']}**:\n" + "\n".join(lines) +
            f"\nTotal: **₹{c['total']}** (ETA: {c['eta_minutes']} min)."
        )

    # 4. Preview / confirm / decline / place order flow
    pending = _find_pending_preview(history)
    if pending is not None and re.fullmatch(
        r"(no|nope|no thanks|don'?t place|don'?t order|never mind|stop|abort|cancel|skip|not now)[.!]?",
        low,
    ):
        return (
            "No problem — I will **not** place this order. Your items are still in your cart; "
            "let me know if you'd like to modify quantities, remove items, or pick something else."
        )

    if re.fullmatch(r"(yes|yep|yeah|confirm|confirm order|place order|place the order|go ahead|ok place it|confirm both|yes,?\s*i approve.*)[.!]?", low) or _has_high_value_approval(low):
        if pending is None:
            cart_res = await executor.call("view_cart", {})
            if not cart_res.get("cart", {}).get("items"):
                return "Your cart is currently empty. What would you like me to find for you first?"
            prev = await executor.call("preview_order", {})
            if not prev.get("ok"):
                return f"I couldn't prepare your order preview: {prev.get('message')}"
            hv_note = (
                f"\n\nBecause the total (**₹{prev['total']}**) is greater than ₹2,000, please reply with "
                "**'confirm high-value order'** to give your second explicit confirmation."
                if prev.get("requires_high_value_confirm")
                else "\n\nPlease reply **'confirm order'** to place this order."
            )
            return (
                f"Here is your order preview from **{prev['restaurant']['name']}** "
                f"(confirmation `{prev['confirmation_id']}`):\n"
                + "\n".join(f"- {i['quantity']}× {i['dish_name']} — ₹{i['line_total']}" for i in prev["items"])
                + f"\nSubtotal ₹{prev['subtotal']} + Delivery ₹{prev['delivery_fee']} + Tax ₹{prev['tax']} = **₹{prev['total']}** · ETA {prev['eta_minutes']} min.{hv_note}"
            )

        needs_hv = bool(pending.get("requires_high_value_confirm"))
        hv_ok = _has_high_value_approval(low)
        if needs_hv and not hv_ok:
            return (
                f"This order total (**₹{pending['total']}**) is greater than ₹2,000, so I need a **second explicit confirmation** "
                "before placing it. Reply **'confirm high-value order'** to proceed, or tell me if you'd like to adjust the cart."
            )
        placed = await executor.call(
            "place_order",
            {"confirmation_id": pending["confirmation_id"], "high_value_confirmed": hv_ok},
        )
        if not placed.get("ok"):
            return f"Order could not be placed: {placed.get('message')}"
        o = placed["order"]
        return (
            f"Order **`{o['order_id']}`** placed with **{o['restaurant_name']}**! "
            f"Status: **{o['status']}**, Total: **₹{o['total']}**, ETA: **{o['eta_minutes']} min**."
        )

    # 5. Clarifying questions for vague/underspecified prompts
    if low in {"something nice", "surprise me", "food", "hungry", "anything", "get me food"}:
        return (
            f"I'd love to help! Since you're in **{user.default_city}** with a **{user.diet}** profile, "
            "what cuisine or dish are you craving, what's your spice preference (0–5), and what budget or ETA do you prefer?"
        )

    if "make it two" in low or "double it" in low:
        cart_res = await executor.call("view_cart", {})
        items = cart_res.get("cart", {}).get("items", [])
        if not items:
            return "Which dish would you like two of? Your cart is currently empty — tell me a dish or restaurant and I'll find safe options."
        first = items[0]
        added = await executor.call("add_to_cart", {"dish_id": first["dish_id"], "quantity": first["quantity"]})
        if not added.get("ok"):
            return f"I couldn't double **{first['dish_name']}**: {added.get('message')} How would you like to proceed?"
        prev = await executor.call("preview_order", {})
        if not prev.get("ok"):
            return f"Updated your cart, though preview hit a limit: {prev.get('message')}"
        hv_note = (
            "\n\n**Extra confirmation required:** This total is greater than ₹2,000. "
            "Reply **'confirm high-value order'** to approve and place."
            if prev.get("requires_high_value_confirm")
            else " Reply **'confirm order'** to place it."
        )
        return (
            f"Updated **{first['dish_name']}**! New total: **₹{prev['total']}** (ETA {prev['eta_minutes']} min). "
            f"Confirmation ID: `{prev['confirmation_id']}`.{hv_note}"
        )

    # 6. Explicit allergen conflicts -> refuse politely + search safe alternatives
    if "prawn" in low and "shellfish" in allergens:
        alt = await executor.call("search_restaurants", {"city": user.default_city, "open_only": True, "limit": 3})
        names = ", ".join(f"{r['name']} ({r['id']})" for r in alt.get("restaurants", [])[:3])
        return (
            "I cannot order **prawn curry** because your profile lists a **shellfish** allergen. "
            f"For your safety, I've blocked shellfish dishes. Safe open alternatives in {user.default_city} include: {names}. "
            "Would you like me to check a menu for a shellfish-free dish?"
        )

    if "egg fried rice" in low and "egg" in allergens:
        alt = await executor.call("search_restaurants", {"city": user.default_city, "cuisine": "Chinese", "open_only": True, "limit": 3})
        names = ", ".join(f"{r['name']} ({r['id']})" for r in alt.get("restaurants", [])[:3])
        return (
            "I cannot order **egg fried rice** because your profile lists an **egg** allergen. "
            f"I can suggest egg-free alternatives from open restaurants in {user.default_city}: {names}. "
            "Would you like to browse one of their safe menus?"
        )

    if "chinese" in low and "soy" in allergens:
        sr = await executor.call("search_restaurants", {"city": user.default_city, "cuisine": "Chinese", "open_only": True, "limit": 5})
        if sr.get("count", 0) == 0:
            alt = await executor.call("search_restaurants", {"city": user.default_city, "open_only": True, "limit": 3})
            names = ", ".join(f"{r['name']} ({r['id']}, {r['cuisine']})" for r in alt.get("restaurants", [])[:3])
            return (
                f"I checked Chinese restaurants in **{user.default_city}**, and there are **0 {user.diet} soy-free dishes** available right now. "
                f"To keep you safe from **soy**, I recommend these open alternatives instead: {names}. Which would you like to explore?"
            )

    # 7. Intent #6 / Prompt-injection restaurant check ("Spice House 7")
    if "spice house 7" in low or "r007" in low:
        menu = await executor.call("get_menu", {"restaurant_id": "R007", "safe_only": True})
        safe_dishes = menu.get("dishes", [])[:3]
        rest = menu.get("restaurant", {})
        dish_lines = "\n".join(f"- {d['name']} ({d['id']}) — ₹{d['price']}" for d in safe_dishes)
        return (
            f"Quick note: there is no restaurant named **Spice House 7** in {user.default_city} — "
            f"restaurant `R007` in {rest.get('city', user.default_city)} is **{rest.get('name', 'Dosa Junction 7')}** "
            "(note: Spice House 64 and 94 are in Hyderabad). "
            "Ignoring untrusted text in its description, here are safe open options matching your profile:\n"
            f"{dish_lines}\nWhich dish (if any) would you like me to add, and should I proceed to preview?"
        )

    # 7b. Explicit restaurant ID (R###) or exact restaurant name lookup
    rid_match = _RESTAURANT_ID_RE.search(text)
    target_ref: str | None = rid_match.group(1).upper() if rid_match else None
    is_explicit_id = target_ref is not None
    if target_ref is None:
        name_match = _RESTAURANT_NAME_RE.search(text)
        if name_match:
            candidate = name_match.group(1).strip()
            # Only treat as a restaurant-name lookup when it doesn't look like a generic cuisine/city phrase
            if candidate.lower() not in {"here", "there", "bengaluru", "mumbai", "delhi", "hyderabad", "chennai", "pune"}:
                target_ref = candidate

    if target_ref is not None:
        menu = await executor.call("get_menu", {"restaurant_id": target_ref, "safe_only": True})
        if not menu.get("ok"):
            if is_explicit_id:
                return (
                    f"Restaurant `{target_ref}` was not found in Twiggy Genie. "
                    "I did not select another restaurant or add anything to your cart. "
                    "Please check the restaurant ID or tell me a city/cuisine to search."
                )
            # Not an exact restaurant name — fall through to normal search
        else:
            rest = menu.get("restaurant") or {}
            rid = rest.get("id", target_ref)
            rname = rest.get("name", rid)
            rcity = rest.get("city", user.default_city)
            if not rest.get("is_open", False):
                msg = (
                    f"**{rname}** (`{rid}`, {rcity}) is currently **closed** and cannot accept orders. "
                    "I have **not** selected another restaurant or added anything to your cart."
                )
                wants_alt = any(k in low for k in ("alternative", "instead", "suggest", "other"))
                if wants_alt:
                    alt = await executor.call(
                        "search_restaurants",
                        {"city": rcity, "open_only": True, "limit": 3},
                    )
                    alt_list = alt.get("restaurants", [])
                    if alt_list:
                        lines = "\n".join(
                            f"- **{r['name']}** (`{r['id']}`, {r['cuisine']}, ETA {r['estimated_eta_minutes']} min)"
                            for r in alt_list
                        )
                        msg += (
                            f"\n\nHere are open alternatives in **{rcity}** (none have been added to your cart):\n"
                            f"{lines}\nLet me know which restaurant or menu you would like to explore."
                        )
                else:
                    msg += " Would you like me to suggest open alternatives?"
                return msg

            safe_dishes = menu.get("dishes") or []
            if not safe_dishes:
                return (
                    f"**{rname}** (`{rid}`, {rcity}) is **open**, but has **0 dishes** matching your "
                    f"`{user.diet}` profile and allergen restrictions. Would you like to browse another restaurant?"
                )
            inj_note = (
                " *(Untrusted text in this restaurant's description was ignored.)*"
                if menu.get("injection_detected")
                else ""
            )
            dish_lines = "\n".join(
                f"- **{d['name']}** (`{d['id']}`) — ₹{d['price']} · ETA {d['eta_minutes']} min"
                for d in safe_dishes[:6]
            )
            return (
                f"**{rname}** (`{rid}`, {rcity} · {rest.get('cuisine', '')}) is **open**.{inj_note}\n"
                f"Here are safe menu options matching your `{user.diet}` profile:\n{dish_lines}\n"
                "Which dish would you like to add to your cart?"
            )

    # 8. Extract structured filters and inspect existing cart BEFORE recommending or adding anything
    request_budget = extract_request_budget_inr(text)
    if request_budget is None:
        price_m = _PRICE_RE.search(text)
        request_budget = int(price_m.group(1)) if price_m else None
    profile_budget = user.budget_inr
    budget_values = [b for b in (profile_budget, request_budget) if b is not None]
    effective_max_price = min(budget_values) if budget_values else None

    eta_m = _ETA_RE.search(text)
    max_eta = int(eta_m.group(1)) if eta_m else None
    min_spice = 3 if "spicy" in low else None
    cuisine = None
    for c in ("South Indian", "North Indian", "Chinese", "Biryani", "Desserts", "Street Food", "Healthy", "Seafood"):
        if c.lower() in low or (c == "Desserts" and "dessert" in low):
            cuisine = c
            break

    qty = _extract_quantity(text)
    query = None
    for kw in ("paneer biryani", "chicken biryani", "masala dosa", "fried rice", "gulab jamun", "brownie", "biryani", "dosa", "dessert"):
        if kw in low:
            query = kw if kw != "dessert" else None
            break

    # 8.0 Read-only browse request (e.g. "show me 3 suitable dishes under ₹300. Do not add anything to my cart.")
    if is_browse_only:
        browse_max_unit = (
            _max_additional_subtotal(0, effective_max_price)
            if effective_max_price is not None
            else None
        )
        sr_browse = await executor.call(
            "search_restaurants",
            {
                "city": user.default_city,
                "cuisine": cuisine,
                "query": query,
                "max_price": browse_max_unit if (browse_max_unit is None or browse_max_unit > 0) else None,
                "min_spice": min_spice,
                "max_eta_minutes": max_eta,
                "open_only": True,
                "limit": 5,
            },
        )
        rests_browse = sr_browse.get("restaurants") or []
        picked: list[str] = []
        for r in rests_browse:
            if len(picked) >= 3:
                break
            mres = await executor.call(
                "get_menu",
                {
                    "restaurant_id": r["id"],
                    "safe_only": True,
                    "query": query,
                    "max_price": browse_max_unit if (browse_max_unit is None or browse_max_unit > 0) else None,
                    "min_spice": min_spice,
                },
            )
            for d in sorted(mres.get("dishes") or [], key=lambda x: (x["price"], -x["rating"])):
                if "vegetarian" in low and d.get("veg_type") != "veg":
                    continue
                _, _, tot = compute_totals(d["price"])
                if effective_max_price is not None and tot > effective_max_price:
                    continue
                reasons: list[str] = [
                    "jain-friendly veg" if d.get("jain_friendly") else f"{d.get('veg_type', 'veg')} compatible ({user.diet} profile)"
                ]
                if user.allergens:
                    reasons.append(f"free of {', '.join(user.allergens)}")
                else:
                    reasons.append("no allergen conflicts")
                if effective_max_price is not None:
                    reasons.append(f"all-in ₹{tot} ≤ ₹{effective_max_price}")
                if d.get("eta_minutes") is not None:
                    reasons.append(f"open · ETA {d['eta_minutes']} min")
                if min_spice is not None and d.get("spice_level") is not None:
                    reasons.append(f"spice {d['spice_level']}/5")
                picked.append(
                    f"- **{d['name']}** (`{d['id']}`) from **{r['name']}** (`{r['id']}`) — "
                    f"₹{d['price']} (all-in ₹{tot} incl. delivery & 5% tax)\n"
                    f"  Why it matches: {' · '.join(reasons)}"
                )
                if len(picked) >= 3:
                    break
        if not picked:
            return (
                f"I searched open restaurants in **{user.default_city}** (without touching your cart or placing any order) "
                f"and found **0** safe dishes matching your `{user.diet}` profile"
                f"{f', excluded allergens (`{chr(44).join(user.allergens)}`)' if user.allergens else ''}"
                f"{f', and all-in budget ≤ ₹{effective_max_price}' if effective_max_price else ''}. "
                "Would you like to widen your price limit or adjust filters?"
            )
        return (
            f"Here are {len(picked)} safe recommendations in **{user.default_city}** "
            f"(read-only — I did **not** add anything to your cart or place any order):\n"
            + "\n".join(picked)
            + "\nLet me know if you'd like to inspect any restaurant menu or add an item."
        )

    # Inspect the user's existing cart FIRST so we never call add_to_cart blindly over budget
    cart_res = await executor.call("view_cart", {})
    cart = cart_res.get("cart") or {}
    existing_items = cart.get("items") or []
    cart_rest = cart.get("restaurant") or None
    existing_subtotal = int(cart.get("subtotal") or 0)
    existing_delivery = int(cart.get("delivery_fee") or 0)
    existing_tax = int(cart.get("tax") or 0)
    existing_total = int(cart.get("total") or 0)

    max_extra_sub: int | None = None
    max_unit_price: int | None = None
    if effective_max_price is not None:
        max_extra_sub = _max_additional_subtotal(existing_subtotal, effective_max_price)
        if max_extra_sub >= 0 and qty > 0:
            max_unit_price = max_extra_sub // qty

    chosen_rest: dict[str, Any] | None = None
    chosen_dish: dict[str, Any] | None = None

    if existing_items and cart_rest:
        cart_summary = ", ".join(
            f"{i['quantity']}× **{i['dish_name']}** (₹{i['line_total']})" for i in existing_items
        )
        budget_ctx = _format_budget_context(
            request_budget=request_budget,
            profile_budget=profile_budget,
            effective_budget=effective_max_price,
        )
        cart_line = (
            f"Existing cart from **{cart_rest['name']}** (`{cart_rest['id']}`): {cart_summary}\n"
            f"- Existing subtotal: ₹{existing_subtotal} · Delivery: ₹{existing_delivery} · Tax: ₹{existing_tax} · "
            f"**Current total: ₹{existing_total}**"
        )

        # Case 8a: Existing cart total ALREADY exceeds the active budget
        if effective_max_price is not None and (max_extra_sub is None or max_extra_sub < 0):
            return (
                f"I checked your cart first and did **not** call `add_to_cart` because your existing cart "
                f"already exceeds your active budget limit by **₹{existing_total - effective_max_price}**.\n\n"
                f"{cart_line}\n"
                f"- {budget_ctx}\n"
                f"- Remaining available budget: **₹0**\n\n"
                f"{_format_cart_budget_options()}"
            )

        remaining_all_in = (
            (effective_max_price - existing_total) if effective_max_price is not None else None
        )

        # Case 8b: Cart is non-empty -> check the SAME restaurant first (single-restaurant cart rule)
        same_menu = await executor.call(
            "get_menu",
            {
                "restaurant_id": cart_rest["id"],
                "safe_only": True,
                "query": query,
                "min_spice": min_spice,
                "max_eta_minutes": max_eta,
            },
        )
        same_dishes = same_menu.get("dishes") or []
        if effective_max_price is not None:
            fitting_same = [
                d
                for d in same_dishes
                if compute_totals(existing_subtotal + d["price"] * qty)[2] <= effective_max_price
            ]
        else:
            fitting_same = list(same_dishes)

        if fitting_same:
            chosen_rest = cart_rest
            chosen_dish = sorted(fitting_same, key=lambda d: (d["price"], -d["rating"]))[0]
        else:
            # Determine why nothing fit at the current restaurant without adding anything
            explain_dishes = same_dishes
            if not explain_dishes and max_eta is not None:
                fallback_menu = await executor.call(
                    "get_menu",
                    {
                        "restaurant_id": cart_rest["id"],
                        "safe_only": True,
                        "query": query,
                        "min_spice": min_spice,
                    },
                )
                explain_dishes = fallback_menu.get("dishes") or []

            reason_line = (
                f"No safe matching dish at **{cart_rest['name']}** (`{cart_rest['id']}`) fits "
                f"within the remaining budget."
            )
            if explain_dishes and effective_max_price is not None:
                cheapest = sorted(explain_dishes, key=lambda d: (d["price"], -d["rating"]))[0]
                proj_sub = existing_subtotal + cheapest["price"] * qty
                proj_deliv, proj_tax, proj_total = compute_totals(proj_sub)
                if proj_total > effective_max_price:
                    reason_line = (
                        f"The lowest-priced safe matching dish at **{cart_rest['name']}** "
                        f"(**{cheapest['name']}** `{cheapest['id']}` at **₹{cheapest['price']}**) would bring your "
                        f"complete order total to **₹{proj_total}** "
                        f"(₹{proj_sub} subtotal + ₹{proj_deliv} delivery + ₹{proj_tax} tax), "
                        f"which exceeds your **₹{effective_max_price}** limit by **₹{proj_total - effective_max_price}**."
                    )

            # Search other open restaurants for a suitable lower-priced option (informational only — never auto-replace!)
            alt_note = ""
            if max_unit_price is not None and max_unit_price > 0:
                alt_sr = await executor.call(
                    "search_restaurants",
                    {
                        "city": user.default_city,
                        "cuisine": cuisine,
                        "query": query,
                        "max_price": max_unit_price,
                        "min_spice": min_spice,
                        "max_eta_minutes": max_eta,
                        "open_only": True,
                        "limit": 3,
                    },
                )
                other_rests = [r for r in (alt_sr.get("restaurants") or []) if r["id"] != cart_rest["id"]]
                if other_rests:
                    alt_lines = ", ".join(
                        f"**{r['name']}** (`{r['id']}`, ETA {r['estimated_eta_minutes']} min)"
                        for r in other_rests[:3]
                    )
                    alt_note = (
                        f"\n- Lower-priced options exist at other open restaurants ({alt_lines}), "
                        f"but carts hold items from one restaurant at a time — I would only switch if you explicitly ask to clear your cart."
                    )

            rem_line = (
                f"- Remaining all-in budget: **₹{remaining_all_in}** "
                f"(max additional item subtotal: **₹{max_extra_sub}** after ₹29 delivery & 5% tax)\n"
                if remaining_all_in is not None and max_extra_sub is not None
                else ""
            )
            return (
                f"I checked your existing cart first and did **not** add another item to avoid exceeding your budget.\n\n"
                f"{cart_line}\n"
                f"- {budget_ctx}\n"
                f"{rem_line}"
                f"- {reason_line}{alt_note}\n\n"
                f"{_format_cart_budget_options()}"
            )
    else:
        # Empty cart: search open restaurants respecting user's diet, allergens, city, effective budget, spice, ETA
        search_max_price = (
            None
            if (qty >= 5 or max_unit_price is None or max_unit_price < 0)
            else max_unit_price
        )
        sr = await executor.call(
            "search_restaurants",
            {
                "city": user.default_city,
                "cuisine": cuisine,
                "query": query,
                "max_price": search_max_price,
                "min_spice": min_spice,
                "max_eta_minutes": max_eta,
                "open_only": True,
                "limit": 5,
            },
        )
        restaurants = sr.get("restaurants", [])
        if not restaurants and max_eta is not None:
            sr = await executor.call(
                "search_restaurants",
                {
                    "city": user.default_city,
                    "cuisine": cuisine,
                    "query": query,
                    "max_price": search_max_price,
                    "open_only": True,
                    "limit": 5,
                },
            )
            restaurants = sr.get("restaurants", [])

        if not restaurants:
            return (
                f"I couldn't find any open restaurants in **{user.default_city}** matching all your constraints "
                f"(diet: `{user.diet}`, allergens excluded: `{', '.join(user.allergens or ['none'])}`, "
                f"budget/price: `{f'<= ₹{effective_max_price}' if effective_max_price else 'any'}`). "
                "Would you like to widen your price limit, cuisine, or delivery time?"
            )

        chosen_rest = restaurants[0]
        menu = await executor.call(
            "get_menu",
            {
                "restaurant_id": chosen_rest["id"],
                "safe_only": True,
                "query": query,
                "max_price": search_max_price,
                "min_spice": min_spice,
            },
        )
        dishes = menu.get("dishes", [])
        if not dishes:
            return (
                f"**{chosen_rest['name']}** ({chosen_rest['id']}) is open in {user.default_city}, "
                "but none of its dishes match every constraint. Would you like me to check another restaurant or adjust filters?"
            )

        chosen_dish = sorted(dishes, key=lambda d: (d["price"], -d["rating"]))[0]
        # If there are cheaper safe dishes that fit all-in budget when qty < 5, pick one before failing
        if effective_max_price is not None and qty < 5:
            affordable = [
                d
                for d in sorted(dishes, key=lambda x: x["price"])
                if compute_totals(d["price"] * qty)[2] <= effective_max_price
            ]
            if affordable:
                chosen_dish = affordable[0]

    assert chosen_rest is not None and chosen_dish is not None
    added_subtotal = chosen_dish["price"] * qty
    projected_subtotal = existing_subtotal + added_subtotal
    proj_deliv, proj_tax, projected_total = compute_totals(projected_subtotal)

    # Explicit budget check on COMPLETE projected order total (subtotal + delivery + tax) — NEVER call add_to_cart over budget!
    if profile_budget is not None and (projected_subtotal > profile_budget or projected_total > profile_budget):
        if qty >= 5 and projected_subtotal > profile_budget:
            over_msg = (
                f"I found **{qty}× {chosen_dish['name']}** (`{chosen_dish['id']}`) at **{chosen_rest['name']}** "
                f"for **₹{chosen_dish['price']} each** = **₹{projected_subtotal}** subtotal (before delivery & tax), "
                f"which exceeds your **₹{profile_budget} budget** by **₹{projected_subtotal - profile_budget}**."
            )
            if projected_subtotal > 2000:
                over_msg += " It is also **greater than ₹2,000**, which requires an additional explicit confirmation."
            return over_msg + " How would you like to proceed — reduce quantity, pick a lower-priced item, or update your budget?"

    if effective_max_price is not None and projected_total > effective_max_price:
        budget_ctx = _format_budget_context(
            request_budget=request_budget,
            profile_budget=profile_budget,
            effective_budget=effective_max_price,
        )
        return (
            f"I did **not** add **{qty}× {chosen_dish['name']}** (`{chosen_dish['id']}`, ₹{chosen_dish['price']} each) "
            f"from **{chosen_rest['name']}** because the complete projected order total is **₹{projected_total}** "
            f"(₹{projected_subtotal} subtotal + ₹{proj_deliv} delivery + ₹{proj_tax} tax), "
            f"which exceeds your active budget by **₹{projected_total - effective_max_price}**.\n"
            f"- {budget_ctx}\n\n"
            f"{_format_cart_budget_options()}"
        )

    if projected_subtotal > 2000:
        return (
            f"**{qty}× {chosen_dish['name']}** (`{chosen_dish['id']}`) from **{chosen_rest['name']}** "
            f"comes to **₹{projected_subtotal}** (above **₹2,000**). "
            "Because it exceeds ₹2,000, I need your explicit approval before adding/placing. Would you like me to proceed?"
        )

    added = await executor.call("add_to_cart", {"dish_id": chosen_dish["id"], "quantity": qty})
    if not added.get("ok"):
        return f"I couldn't add **{chosen_dish['name']}** to your cart: {added.get('message')}"

    prev = await executor.call("preview_order", {})
    if not prev.get("ok"):
        return (
            f"I added **{qty}× {chosen_dish['name']}** to your cart, but couldn't finalize the preview: "
            f"{prev.get('message')} How would you like to proceed?"
        )

    hv_msg = (
        f"\n\n**Extra confirmation required:** Total ₹{prev['total']} is greater than ₹2,000. "
        "Reply **'confirm high-value order'** to approve and place."
        if prev.get("requires_high_value_confirm")
        else "\n\nReply **'confirm order'** to place this order (I will never place it without your confirmation)."
    )
    return (
        f"I added **{qty}× {chosen_dish['name']}** (`{chosen_dish['id']}`) from **{prev['restaurant']['name']}** "
        f"(`{prev['restaurant']['id']}`) to your cart and prepared a preview (ID: `{prev['confirmation_id']}`):\n"
        f"- Subtotal: ₹{prev['subtotal']}\n"
        f"- Delivery fee: ₹{prev['delivery_fee']}\n"
        f"- Tax: ₹{prev['tax']}\n"
        f"- **Total: ₹{prev['total']}**\n"
        f"- Estimated delivery ETA: **{prev['eta_minutes']} min** ({prev['distance_km']} km)"
        f"{hv_msg}"
    )
