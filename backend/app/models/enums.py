from __future__ import annotations

from enum import Enum


class DietType(str, Enum):
    """Canonical user dietary preference values."""

    VEG = "veg"
    NONVEG = "nonveg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"


class VegType(str, Enum):
    """Dataset dish veg_type values (preserved verbatim from dishes.json)."""

    VEG = "veg"
    EGG = "egg"
    NONVEG = "nonveg"


class OrderStatus(str, Enum):
    """Required Twiggy Genie order lifecycle states."""

    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


ORDER_LIFECYCLE_SEQUENCE: list[OrderStatus] = [
    OrderStatus.PLACED,
    OrderStatus.ACCEPTED,
    OrderStatus.PREPARING,
    OrderStatus.OUT_FOR_DELIVERY,
    OrderStatus.DELIVERED,
]

CANCELLABLE_STATUSES: set[OrderStatus] = {
    OrderStatus.PLACED,
    OrderStatus.ACCEPTED,
    OrderStatus.PREPARING,
}

KNOWN_ALLERGENS: set[str] = {
    "dairy",
    "gluten",
    "soy",
    "peanut",
    "tree_nut",
    "egg",
    "shellfish",
}

SUPPORTED_CITIES: list[str] = [
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
]

# Deterministic city-center coordinates used when only a city name is supplied
CITY_DEFAULT_COORDS: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}
