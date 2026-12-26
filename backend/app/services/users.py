from __future__ import annotations

import secrets
import uuid

from sqlalchemy.orm import Session

from app.auth.security import create_access_token, hash_password
from app.guardrails.exceptions import GuardrailViolation
from app.guardrails.rules import normalize_allergens, normalize_diet
from app.models.enums import CITY_DEFAULT_COORDS, DietType
from app.models.user import Address, User


def default_coords_for_city(city: str) -> tuple[float, float]:
    for known, coords in CITY_DEFAULT_COORDS.items():
        if known.lower() == (city or "").strip().lower():
            return coords
    return CITY_DEFAULT_COORDS["Bengaluru"]


def create_user_account(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str = "Twiggy User",
    diet: str = DietType.VEG.value,
    allergens: list[str] | None = None,
    default_city: str = "Bengaluru",
    budget_inr: int | None = None,
    is_eval_user: bool = False,
) -> User:
    normalized_email = email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        raise GuardrailViolation(
            "EMAIL_EXISTS",
            f"An account with email '{normalized_email}' already exists.",
            http_status=409,
        )

    norm_diet = normalize_diet(diet).value
    norm_allergens = normalize_allergens(allergens)
    city = (default_city or "Bengaluru").strip()
    if budget_inr is not None and budget_inr < 0:
        raise GuardrailViolation("INVALID_BUDGET", "Budget cannot be negative.", http_status=422)

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=full_name.strip() or "Twiggy User",
        diet=norm_diet,
        allergens=norm_allergens,
        default_city=city,
        budget_inr=budget_inr,
        is_eval_user=is_eval_user,
    )
    db.add(user)
    db.flush()

    lat, lng = default_coords_for_city(city)
    db.add(
        Address(
            user_id=user.id,
            label="Default",
            line1=f"Central {city}",
            city=city,
            lat=lat,
            lng=lng,
            is_default=True,
        )
    )
    db.commit()
    db.refresh(user)
    return user


def create_eval_user_and_token(
    db: Session,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int | None = None,
) -> tuple[User, str]:
    """Create a fresh isolated eval user and return its JWT bearer token."""
    short_id = uuid.uuid4().hex[:12]
    email = f"eval-{short_id}@twiggy-genie.local"
    user = create_user_account(
        db,
        email=email,
        password=secrets.token_urlsafe(24),
        full_name=f"Eval User {short_id[:6]}",
        diet=diet,
        allergens=allergens or [],
        default_city=city,
        budget_inr=budget,
        is_eval_user=True,
    )
    token = create_access_token(
        user.id,
        extra_claims={"is_eval_user": True, "diet": user.diet, "city": user.default_city},
    )
    return user, token


def get_default_address(db: Session, user: User) -> Address | None:
    addr = (
        db.query(Address)
        .filter(Address.user_id == user.id, Address.is_default.is_(True))
        .first()
    )
    if addr is not None:
        return addr
    return db.query(Address).filter(Address.user_id == user.id).first()


def ensure_default_address(db: Session, user: User) -> Address:
    addr = get_default_address(db, user)
    if addr is not None:
        return addr
    lat, lng = default_coords_for_city(user.default_city)
    addr = Address(
        user_id=user.id,
        label="Default",
        line1=f"Central {user.default_city}",
        city=user.default_city,
        lat=lat,
        lng=lng,
        is_default=True,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return addr
