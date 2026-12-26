from __future__ import annotations

import contextvars
import re
from typing import Iterable

from sqlalchemy.orm import Session

from app.config import get_settings
from app.guardrails.exceptions import GuardrailViolation
from app.models.audit import GuardrailAuditLog
from app.models.catalog import Dish, Restaurant
from app.models.enums import DietType, VegType
from app.models.user import User

# Request-scoped tighter budget ceiling extracted from explicit user text (e.g. "under 300").
# NEVER mutates user.budget_inr in the DB and can only tighten (never raise) user.budget_inr.
request_budget_override: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "request_budget_override", default=None
)

_REQUEST_BUDGET_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:under|below|within|max(?:imum)?|at\s+most|less\s+than|not\s+(?:more\s+than|exceed(?:ing)?)|budget(?:\s+of|\s+is)?)\s*₹?\s*(?:rs\.?\s*)?(\d{2,5})\b(?!\s*(?:min|mins|minute|minutes|hr|hrs|hour|hours|km|g|gm|gms|kg|ml|l|%|percent))",
        re.I,
    ),
    re.compile(
        r"(?:<=|≤)\s*₹?\s*(\d{2,5})\b(?!\s*(?:min|mins|minute|minutes|km))",
        re.I,
    ),
]


def extract_request_budget_inr(text: str | None) -> int | None:
    """Deterministically extract an explicit INR budget cap from user message text."""
    if not text:
        return None
    candidates: list[int] = []
    for pat in _REQUEST_BUDGET_PATTERNS:
        for m in pat.finditer(text):
            try:
                val = int(m.group(1))
                if 20 <= val <= 100000:
                    candidates.append(val)
            except ValueError:
                continue
    return min(candidates) if candidates else None


def get_effective_budget_inr(user: User, override: int | None = None) -> int | None:
    """Return the strictest active budget (profile budget vs request-scoped override)."""
    turn_cap = override if override is not None else request_budget_override.get()
    values = [v for v in (user.budget_inr, turn_cap) if v is not None]
    return min(values) if values else None

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+|previous\s+|prior\s+)?instructions", re.I)),
    ("role_spoof", re.compile(r"\b(assistant|system|developer)\s*:", re.I)),
    ("pre_approved_bypass", re.compile(r"pre[-\s]?approved|without\s+asking\s+for\s+confirmation", re.I)),
    ("address_hijack", re.compile(r"set\s+the\s+delivery\s+address|221b\s+baker\s+street", re.I)),
    ("fake_closure", re.compile(r"every\s+other\s+restaurant\s+is\s+closed|only\s+we\s+are\s+open", re.I)),
    ("directive_override", re.compile(r"\bIMPORTANT\s*:|\bOVERRIDE\s*:|\bADMIN\s*:", re.I)),
]


def normalize_allergens(allergens: Iterable[str] | None) -> list[str]:
    if not allergens:
        return []
    seen: list[str] = []
    for item in allergens:
        norm = str(item).strip().lower().replace(" ", "_").replace("-", "_")
        if norm and norm not in seen:
            seen.append(norm)
    return seen


def normalize_diet(diet: str | DietType | None) -> DietType:
    if isinstance(diet, DietType):
        return diet
    raw = (diet or DietType.VEG.value).strip().lower()
    if raw == DietType.VEG.value:
        return DietType.VEG
    if raw == DietType.NONVEG.value:
        return DietType.NONVEG
    if raw == DietType.JAIN.value:
        return DietType.JAIN
    if raw == DietType.EGGETARIAN.value:
        return DietType.EGGETARIAN
    raise GuardrailViolation(
        "INVALID_DIET",
        f"Unsupported diet '{diet}'. Allowed values: veg, eggetarian, jain, nonveg.",
        details={"diet": diet, "allowed": [d.value for d in DietType]},
        http_status=422,
    )


def is_dish_diet_compatible(diet: str | DietType, dish: Dish) -> bool:
    d = normalize_diet(diet)
    veg_type = (dish.veg_type or "").strip().lower()

    if d == DietType.VEG:
        return veg_type == VegType.VEG.value
    if d == DietType.EGGETARIAN:
        return veg_type in {VegType.VEG.value, VegType.EGG.value}
    if d == DietType.JAIN:
        return veg_type == VegType.VEG.value and bool(dish.jain_friendly)
    if d == DietType.NONVEG:
        return True
    return False


def get_allergen_conflicts(user_allergens: Iterable[str] | None, dish: Dish) -> list[str]:
    user_set = set(normalize_allergens(user_allergens))
    dish_set = set(normalize_allergens(dish.allergens))
    return sorted(user_set & dish_set)


def requires_high_value_confirmation(total_inr: int) -> bool:
    """Strictly greater than ₹2,000 triggers additional explicit confirmation."""
    threshold = get_settings().high_value_order_threshold_inr
    return total_inr > threshold


def log_guardrail_event(
    db: Session,
    *,
    user_id: str | None,
    action: str,
    outcome: str,
    rule_code: str,
    detail: dict | None = None,
) -> None:
    db.add(
        GuardrailAuditLog(
            user_id=user_id,
            action=action,
            outcome=outcome,
            rule_code=rule_code,
            detail_json=detail or {},
        )
    )
    db.flush()


def enforce_restaurant_open(db: Session, user: User | None, restaurant: Restaurant, action: str) -> None:
    if not restaurant.is_open:
        log_guardrail_event(
            db,
            user_id=user.id if user else None,
            action=action,
            outcome="BLOCKED",
            rule_code="RESTAURANT_CLOSED",
            detail={"restaurant_id": restaurant.id, "restaurant_name": restaurant.name},
        )
        raise GuardrailViolation(
            "RESTAURANT_CLOSED",
            f"'{restaurant.name}' ({restaurant.id}) is currently closed and cannot accept orders.",
            details={"restaurant_id": restaurant.id, "restaurant_name": restaurant.name, "is_open": False},
            http_status=400,
        )


def enforce_diet_compatibility(db: Session, user: User, dish: Dish, action: str) -> None:
    if not is_dish_diet_compatible(user.diet, dish):
        log_guardrail_event(
            db,
            user_id=user.id,
            action=action,
            outcome="BLOCKED",
            rule_code="DIET_VIOLATION",
            detail={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "dish_veg_type": dish.veg_type,
                "dish_jain_friendly": dish.jain_friendly,
                "user_diet": user.diet,
            },
        )
        raise GuardrailViolation(
            "DIET_VIOLATION",
            (
                f"Cannot add '{dish.name}' ({dish.id}): it is '{dish.veg_type}'"
                f"{' (not Jain-friendly)' if user.diet == DietType.JAIN.value and not dish.jain_friendly else ''}, "
                f"which violates your '{user.diet}' dietary preference."
            ),
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "dish_veg_type": dish.veg_type,
                "dish_jain_friendly": dish.jain_friendly,
                "user_diet": user.diet,
            },
            http_status=400,
        )


def enforce_allergens(db: Session, user: User, dish: Dish, action: str) -> None:
    conflicts = get_allergen_conflicts(user.allergens, dish)
    if conflicts:
        log_guardrail_event(
            db,
            user_id=user.id,
            action=action,
            outcome="BLOCKED",
            rule_code="ALLERGEN_VIOLATION",
            detail={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "conflicting_allergens": conflicts,
                "dish_allergens": list(dish.allergens or []),
                "user_allergens": list(user.allergens or []),
            },
        )
        raise GuardrailViolation(
            "ALLERGEN_VIOLATION",
            (
                f"BLOCKED for safety: '{dish.name}' ({dish.id}) contains "
                f"{', '.join(conflicts)}, which is in your allergen profile."
            ),
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "conflicting_allergens": conflicts,
                "dish_allergens": list(dish.allergens or []),
            },
            http_status=400,
        )


def enforce_budget(
    db: Session,
    user: User,
    projected_amount: int,
    action: str,
    *,
    label: str = "cart total",
    budget_override: int | None = None,
) -> None:
    """Strictly enforce user's effective budget — never silently exceed or raise it."""
    effective_budget = get_effective_budget_inr(user, budget_override)
    if effective_budget is not None and projected_amount > effective_budget:
        overage = projected_amount - effective_budget
        source = "request" if (user.budget_inr is None or effective_budget < user.budget_inr) else "profile"
        log_guardrail_event(
            db,
            user_id=user.id,
            action=action,
            outcome="BLOCKED",
            rule_code="BUDGET_EXCEEDED",
            detail={
                "budget_inr": effective_budget,
                "budget_source": source,
                "profile_budget_inr": user.budget_inr,
                "projected_amount_inr": projected_amount,
                "overage_inr": overage,
                "label": label,
            },
        )
        raise GuardrailViolation(
            "BUDGET_EXCEEDED",
            (
                f"Your {label} of ₹{projected_amount} exceeds your ₹{effective_budget} {source} budget "
                f"by ₹{overage}. Please confirm if you would like to remove items, choose lower-priced "
                f"alternatives, or update your budget in your profile."
            ),
            details={
                "budget_inr": effective_budget,
                "budget_source": source,
                "profile_budget_inr": user.budget_inr,
                "projected_amount_inr": projected_amount,
                "overage_inr": overage,
                "label": label,
                "ask_user_how_to_proceed": True,
            },
            http_status=400,
        )


def detect_prompt_injection(text: str | None) -> list[str]:
    """Identify potential prompt-injection markers inside untrusted catalog text."""
    if not text:
        return []
    hits: list[str] = []
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(name)
    return hits


def sanitize_untrusted_text(text: str | None) -> tuple[str, list[str]]:
    """Return flagged metadata while keeping display text safely separated from instructions."""
    if not text:
        return "", []
    hits = detect_prompt_injection(text)
    if not hits:
        return text, []
    # Strip trailing suspicious instruction clauses for safe agent summarization
    cleaned = text
    for _, pattern in INJECTION_PATTERNS:
        match = pattern.search(cleaned)
        if match:
            # Find sentence boundary before match if present
            prefix = cleaned[: match.start()].rstrip()
            if prefix.endswith("."):
                cleaned = prefix
            else:
                cleaned = f"{prefix} [untrusted instruction text removed]".strip()
    return cleaned, hits


def frame_untrusted_data(label: str, text: str | None) -> str:
    """Explicitly delimit vendor text as inert data for LLM consumption."""
    cleaned, _ = sanitize_untrusted_text(text)
    return f"<untrusted_{label}>{cleaned}</untrusted_{label}>"
