from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.guardrails.exceptions import GuardrailViolation
from app.guardrails.rules import (
    detect_prompt_injection,
    frame_untrusted_data,
    get_allergen_conflicts,
    is_dish_diet_compatible,
    normalize_allergens,
    normalize_diet,
    sanitize_untrusted_text,
)
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.services.eta import calculate_eta_minutes
from app.services.users import default_coords_for_city, get_default_address


def _user_coords(db: Session, user: User | None, fallback_city: str | None = None) -> tuple[float, float]:
    if user is not None:
        addr = get_default_address(db, user)
        if addr is not None:
            return addr.lat, addr.lng
        return default_coords_for_city(user.default_city)
    return default_coords_for_city(fallback_city or "Bengaluru")


def serialize_restaurant(
    r: Restaurant,
    *,
    dest_lat: float,
    dest_lng: float,
    avg_prep: int = 18,
    matching_dish_count: int | None = None,
    include_framed_description: bool = False,
) -> dict:
    distance_km, travel_min, eta_min = calculate_eta_minutes(r.lat, r.lng, dest_lat, dest_lng, avg_prep)
    cleaned_desc, injection_flags = sanitize_untrusted_text(r.description)
    data = {
        "id": r.id,
        "name": r.name,
        "city": r.city,
        "cuisine": r.cuisine,
        "description": cleaned_desc,
        "raw_description_has_injection_warning": bool(injection_flags),
        "injection_flags": injection_flags,
        "lat": r.lat,
        "lng": r.lng,
        "rating": r.rating,
        "open_hours": r.open_hours,
        "is_open": r.is_open,
        "price_band": r.price_band,
        "distance_km": distance_km,
        "travel_minutes": travel_min,
        "estimated_eta_minutes": eta_min,
    }
    if matching_dish_count is not None:
        data["matching_dish_count"] = matching_dish_count
    if include_framed_description:
        data["untrusted_description_data"] = frame_untrusted_data("restaurant_description", r.description)
    return data


def serialize_dish(
    d: Dish,
    *,
    restaurant: Restaurant,
    dest_lat: float,
    dest_lng: float,
    user_diet: str | None = None,
    user_allergens: list[str] | None = None,
) -> dict:
    distance_km, travel_min, eta_min = calculate_eta_minutes(
        restaurant.lat, restaurant.lng, dest_lat, dest_lng, d.prep_minutes
    )
    diet_ok = is_dish_diet_compatible(user_diet, d) if user_diet else True
    conflicts = get_allergen_conflicts(user_allergens, d) if user_allergens else []
    return {
        "id": d.id,
        "restaurant_id": d.restaurant_id,
        "restaurant_name": restaurant.name,
        "name": d.name,
        "veg_type": d.veg_type,
        "jain_friendly": d.jain_friendly,
        "spice_level": d.spice_level,
        "allergens": list(d.allergens or []),
        "price": d.price,
        "prep_minutes": d.prep_minutes,
        "rating": d.rating,
        "distance_km": distance_km,
        "travel_minutes": travel_min,
        "eta_minutes": eta_min,
        "diet_compatible": diet_ok,
        "allergen_conflicts": conflicts,
        "is_safe_for_user": diet_ok and not conflicts,
    }


def search_restaurants(
    db: Session,
    *,
    user: User | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: int | None = None,
    max_price_band: int | None = None,
    min_rating: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_eta_minutes: int | None = None,
    open_only: bool = False,
    limit: int = 20,
    include_framed_description: bool = False,
) -> list[dict]:
    effective_city = (city or (user.default_city if user else None) or "").strip() or None
    effective_diet = normalize_diet(diet).value if diet else (user.diet if user else None)
    effective_allergens = normalize_allergens(
        exclude_allergens if exclude_allergens is not None else (user.allergens if user else [])
    )

    q = db.query(Restaurant)
    if effective_city:
        q = q.filter(func.lower(Restaurant.city) == effective_city.lower())
    if cuisine:
        q = q.filter(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= min_rating)
    if max_price_band is not None:
        q = q.filter(Restaurant.price_band <= max_price_band)
    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))

    restaurants = q.order_by(Restaurant.rating.desc(), Restaurant.id.asc()).all()
    dest_lat, dest_lng = _user_coords(db, user, effective_city)

    # Preload dishes for candidate restaurants to support dish-level search and safety counts
    r_ids = [r.id for r in restaurants]
    dishes_by_rest: dict[str, list[Dish]] = {rid: [] for rid in r_ids}
    if r_ids:
        for d in db.query(Dish).filter(Dish.restaurant_id.in_(r_ids)).all():
            dishes_by_rest[d.restaurant_id].append(d)

    q_lower = (query or "").strip().lower()
    results: list[dict] = []

    for r in restaurants:
        r_dishes = dishes_by_rest.get(r.id, [])
        avg_prep = int(round(sum(d.prep_minutes for d in r_dishes) / len(r_dishes))) if r_dishes else 18

        safe_dishes = []
        for d in r_dishes:
            if effective_diet and not is_dish_diet_compatible(effective_diet, d):
                continue
            if effective_allergens and get_allergen_conflicts(effective_allergens, d):
                continue
            if max_price is not None and d.price > max_price:
                continue
            if min_spice is not None and d.spice_level < min_spice:
                continue
            if max_spice is not None and d.spice_level > max_spice:
                continue
            safe_dishes.append(d)

        # Match query against restaurant name, id, cuisine, OR dish names
        if q_lower:
            name_hit = (
                q_lower in r.name.lower()
                or q_lower in r.id.lower()
                or q_lower in r.cuisine.lower()
            )
            dish_hits = [d for d in safe_dishes if q_lower in d.name.lower()]
            if not name_hit and not dish_hits:
                continue
            matching_count = len(dish_hits) if dish_hits else len(safe_dishes)
        else:
            matching_count = len(safe_dishes)

        has_dish_filters = any(
            v is not None for v in (max_price, min_spice, max_spice)
        ) or bool(effective_diet or effective_allergens)
        if has_dish_filters and matching_count == 0:
            # If user explicitly queried the restaurant by name/id, keep it visible with 0 safe dishes
            if not (q_lower and (q_lower in r.name.lower() or q_lower in r.id.lower())):
                continue

        entry = serialize_restaurant(
            r,
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            avg_prep=avg_prep,
            matching_dish_count=matching_count,
            include_framed_description=include_framed_description,
        )
        if max_eta_minutes is not None and entry["estimated_eta_minutes"] > max_eta_minutes:
            continue

        # Attach top 3 safe matching dishes (zero extra DB queries) to cut redundant get_menu round-trips
        candidate_dishes = [d for d in safe_dishes if q_lower in d.name.lower()] if (q_lower and any(q_lower in d.name.lower() for d in safe_dishes)) else safe_dishes
        ranked_dishes = sorted(candidate_dishes, key=lambda d: (d.price, -d.rating))[:3]
        entry["top_matching_dishes"] = [
            {
                "id": d.id,
                "name": d.name,
                "price": d.price,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": list(d.allergens or []),
                "prep_minutes": d.prep_minutes,
                "rating": d.rating,
                "eta_minutes": calculate_eta_minutes(r.lat, r.lng, dest_lat, dest_lng, d.prep_minutes)[2],
            }
            for d in ranked_dishes
        ]
        results.append(entry)

    # Sort open restaurants ahead of closed, then rating desc
    results.sort(key=lambda x: (not x["is_open"], -x["rating"], x["estimated_eta_minutes"]))
    return results[: max(1, min(limit, 120))]


def get_restaurant_menu(
    db: Session,
    *,
    restaurant_id: str,
    user: User | None = None,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    filter_safe_only: bool = False,
    query: str | None = None,
    max_price: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_eta_minutes: int | None = None,
    include_framed_description: bool = False,
) -> dict:
    rid = restaurant_id.strip().upper()
    restaurant = db.get(Restaurant, rid)
    if restaurant is None:
        # Allow case-insensitive name lookup if someone passes name instead of ID
        restaurant = (
            db.query(Restaurant)
            .filter(func.lower(Restaurant.name) == restaurant_id.strip().lower())
            .first()
        )
    if restaurant is None:
        raise GuardrailViolation(
            "RESTAURANT_NOT_FOUND",
            f"Restaurant '{restaurant_id}' was not found.",
            http_status=404,
        )

    effective_diet = normalize_diet(diet).value if diet else (user.diet if user else None)
    effective_allergens = normalize_allergens(
        exclude_allergens if exclude_allergens is not None else (user.allergens if user else [])
    )

    dest_lat, dest_lng = _user_coords(db, user, restaurant.city)
    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == restaurant.id)
        .order_by(Dish.id.asc())
        .all()
    )

    q_lower = (query or "").strip().lower()
    serialized_dishes: list[dict] = []
    for d in dishes:
        if q_lower and q_lower not in d.name.lower():
            continue
        if max_price is not None and d.price > max_price:
            continue
        if min_spice is not None and d.spice_level < min_spice:
            continue
        if max_spice is not None and d.spice_level > max_spice:
            continue

        item = serialize_dish(
            d,
            restaurant=restaurant,
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            user_diet=effective_diet,
            user_allergens=effective_allergens,
        )
        if filter_safe_only and not item["is_safe_for_user"]:
            continue
        if max_eta_minutes is not None and item["eta_minutes"] > max_eta_minutes:
            continue
        serialized_dishes.append(item)

    avg_prep = int(round(sum(d.prep_minutes for d in dishes) / len(dishes))) if dishes else 18
    rest_data = serialize_restaurant(
        restaurant,
        dest_lat=dest_lat,
        dest_lng=dest_lng,
        avg_prep=avg_prep,
        matching_dish_count=len(serialized_dishes),
        include_framed_description=include_framed_description,
    )
    return {
        "restaurant": rest_data,
        "dishes": serialized_dishes,
        "total_dishes": len(dishes),
        "returned_dishes": len(serialized_dishes),
        "applied_diet_filter": effective_diet,
        "applied_allergen_exclusions": effective_allergens,
        "injection_detected": bool(detect_prompt_injection(restaurant.description)),
    }
