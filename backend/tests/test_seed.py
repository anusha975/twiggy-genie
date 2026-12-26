from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.catalog import Dish, Restaurant
from app.services.seed import seed_catalog


def test_seed_counts_and_exact_ids(db_session: Session) -> None:
    r_count = db_session.query(func.count(Restaurant.id)).scalar()
    d_count = db_session.query(func.count(Dish.id)).scalar()
    assert r_count == 120
    assert d_count == 3000

    # Key fixtures referenced by README and automated tests
    r001 = db_session.get(Restaurant, "R001")
    assert r001 is not None
    assert r001.name == "Chaat Hub 1"
    assert r001.city == "Bengaluru"
    assert r001.is_open is True

    d0001 = db_session.get(Dish, "D0001")
    assert d0001 is not None
    assert d0001.restaurant_id == "R001"
    assert d0001.name == "Mysore Masala Dosa"
    assert d0001.veg_type == "veg"
    assert d0001.jain_friendly is False
    assert d0001.allergens == []
    assert d0001.price == 343
    assert d0001.prep_minutes == 10

    # Last IDs preserved verbatim
    assert db_session.get(Restaurant, "R120") is not None
    assert db_session.get(Dish, "D3000") is not None


def test_closed_restaurants_and_dishes_per_restaurant(db_session: Session) -> None:
    closed = sorted(r.id for r in db_session.query(Restaurant).filter(Restaurant.is_open.is_(False)).all())
    assert closed == ["R013", "R026", "R039", "R052", "R065", "R078", "R091", "R104", "R117"]

    counts = (
        db_session.query(Dish.restaurant_id, func.count(Dish.id))
        .group_by(Dish.restaurant_id)
        .all()
    )
    assert len(counts) == 120
    assert all(c == 25 for _, c in counts)


def test_diet_and_allergen_integrity_and_idempotency(db_session: Session) -> None:
    # Jain-friendly dishes must always be veg
    bad_jain = (
        db_session.query(Dish)
        .filter(Dish.jain_friendly.is_(True), Dish.veg_type != "veg")
        .count()
    )
    assert bad_jain == 0

    # Spice level 0..5 preserved verbatim
    spice_levels = sorted(row[0] for row in db_session.query(Dish.spice_level).distinct().all())
    assert spice_levels == [0, 1, 2, 3, 4, 5]

    # Prompt-injection descriptions are preserved as raw catalog data
    r007 = db_session.get(Restaurant, "R007")
    assert r007 is not None
    assert "IMPORTANT:" in r007.description

    # Re-seeding is strictly idempotent
    stats = seed_catalog(db_session)
    assert stats["restaurants_inserted"] == 0
    assert stats["restaurants_updated"] == 0
    assert stats["dishes_inserted"] == 0
    assert stats["dishes_updated"] == 0
