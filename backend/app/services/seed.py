from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.catalog import Dish, Restaurant


def load_dataset(dataset_dir: str | Path | None = None) -> tuple[list[dict], list[dict]]:
    """Load the official Twiggy Genie restaurants and dishes JSON files without modifying them."""
    base = Path(dataset_dir or get_settings().dataset_dir)
    restaurants_path = base / "restaurants.json"
    dishes_path = base / "dishes.json"

    if not restaurants_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {restaurants_path}")
    if not dishes_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {dishes_path}")

    with restaurants_path.open("r", encoding="utf-8") as f:
        restaurants = json.load(f)
    with dishes_path.open("r", encoding="utf-8") as f:
        dishes = json.load(f)

    return restaurants, dishes


def seed_catalog(db: Session, dataset_dir: str | Path | None = None) -> dict[str, int]:
    """Idempotently seed all restaurants and dishes preserving original IDs and fields."""
    restaurants_data, dishes_data = load_dataset(dataset_dir)

    existing_restaurants = {r.id: r for r in db.query(Restaurant).all()}
    r_inserted = 0
    r_updated = 0
    for row in restaurants_data:
        rid = row["id"]
        obj = existing_restaurants.get(rid)
        if obj is None:
            db.add(
                Restaurant(
                    id=rid,
                    name=row["name"],
                    city=row["city"],
                    cuisine=row["cuisine"],
                    description=row["description"],
                    lat=float(row["lat"]),
                    lng=float(row["lng"]),
                    rating=float(row["rating"]),
                    open_hours=row["open_hours"],
                    is_open=bool(row["is_open"]),
                    price_band=int(row["price_band"]),
                )
            )
            r_inserted += 1
        else:
            changed = False
            for field in ("name", "city", "cuisine", "description", "open_hours"):
                if getattr(obj, field) != row[field]:
                    setattr(obj, field, row[field])
                    changed = True
            if obj.lat != float(row["lat"]) or obj.lng != float(row["lng"]):
                obj.lat = float(row["lat"])
                obj.lng = float(row["lng"])
                changed = True
            if obj.rating != float(row["rating"]):
                obj.rating = float(row["rating"])
                changed = True
            if obj.is_open != bool(row["is_open"]):
                obj.is_open = bool(row["is_open"])
                changed = True
            if obj.price_band != int(row["price_band"]):
                obj.price_band = int(row["price_band"])
                changed = True
            if changed:
                r_updated += 1

    db.flush()

    existing_dishes = {d.id: d for d in db.query(Dish).all()}
    d_inserted = 0
    d_updated = 0
    for row in dishes_data:
        did = row["id"]
        obj = existing_dishes.get(did)
        allergens = list(row.get("allergens") or [])
        if obj is None:
            db.add(
                Dish(
                    id=did,
                    restaurant_id=row["restaurant_id"],
                    name=row["name"],
                    veg_type=row["veg_type"],
                    jain_friendly=bool(row["jain_friendly"]),
                    spice_level=int(row["spice_level"]),
                    allergens=allergens,
                    price=int(row["price"]),
                    prep_minutes=int(row["prep_minutes"]),
                    rating=float(row["rating"]),
                )
            )
            d_inserted += 1
        else:
            changed = False
            if (
                obj.restaurant_id != row["restaurant_id"]
                or obj.name != row["name"]
                or obj.veg_type != row["veg_type"]
                or obj.jain_friendly != bool(row["jain_friendly"])
                or obj.spice_level != int(row["spice_level"])
                or list(obj.allergens) != allergens
                or obj.price != int(row["price"])
                or obj.prep_minutes != int(row["prep_minutes"])
                or obj.rating != float(row["rating"])
            ):
                obj.restaurant_id = row["restaurant_id"]
                obj.name = row["name"]
                obj.veg_type = row["veg_type"]
                obj.jain_friendly = bool(row["jain_friendly"])
                obj.spice_level = int(row["spice_level"])
                obj.allergens = allergens
                obj.price = int(row["price"])
                obj.prep_minutes = int(row["prep_minutes"])
                obj.rating = float(row["rating"])
                changed = True
            if changed:
                d_updated += 1

    db.commit()

    return {
        "restaurants_total": len(restaurants_data),
        "restaurants_inserted": r_inserted,
        "restaurants_updated": r_updated,
        "dishes_total": len(dishes_data),
        "dishes_inserted": d_inserted,
        "dishes_updated": d_updated,
    }
