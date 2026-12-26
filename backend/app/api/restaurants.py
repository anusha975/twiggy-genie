from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database import get_db
from app.models.enums import KNOWN_ALLERGENS, SUPPORTED_CITIES
from app.models.user import User
from app.services.catalog import get_restaurant_menu, search_restaurants

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.get("/meta")
def catalog_meta() -> dict:
    return {
        "cities": SUPPORTED_CITIES,
        "allergens": sorted(KNOWN_ALLERGENS),
        "diets": ["veg", "eggetarian", "jain", "nonveg"],
        "cuisines": [
            "Biryani",
            "Chinese",
            "Desserts",
            "Healthy",
            "North Indian",
            "Seafood",
            "South Indian",
            "Street Food",
        ],
    }


@router.get("")
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    diet: str | None = None,
    exclude_allergens: str | None = Query(default=None, description="Comma-separated allergens"),
    max_price: int | None = Query(default=None, ge=0),
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    open_only: bool = False,
    limit: int = Query(default=30, ge=1, le=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    allergens_list = (
        [a.strip() for a in exclude_allergens.split(",") if a.strip()]
        if exclude_allergens is not None
        else None
    )
    results = search_restaurants(
        db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        query=query,
        diet=diet,
        exclude_allergens=allergens_list,
        max_price=max_price,
        max_price_band=max_price_band,
        min_rating=min_rating,
        min_spice=min_spice,
        max_spice=max_spice,
        max_eta_minutes=max_eta_minutes,
        open_only=open_only,
        limit=limit,
    )
    return {"restaurants": results, "count": len(results)}


@router.get("/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    diet: str | None = None,
    exclude_allergens: str | None = Query(default=None, description="Comma-separated allergens"),
    safe_only: bool = False,
    query: str | None = None,
    max_price: int | None = Query(default=None, ge=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    allergens_list = (
        [a.strip() for a in exclude_allergens.split(",") if a.strip()]
        if exclude_allergens is not None
        else None
    )
    return get_restaurant_menu(
        db,
        restaurant_id=restaurant_id,
        user=current_user,
        diet=diet,
        exclude_allergens=allergens_list,
        filter_safe_only=safe_only,
        query=query,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_eta_minutes=max_eta_minutes,
    )
