from __future__ import annotations

import math

from app.config import get_settings


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance between two WGS-84 coordinates in kilometres."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def calculate_travel_minutes(distance_km: float) -> int:
    settings = get_settings()
    if distance_km <= 0:
        return settings.delivery_traffic_buffer_minutes
    travel = (distance_km / settings.avg_delivery_speed_kmph) * 60.0
    return max(5, int(math.ceil(travel + settings.delivery_traffic_buffer_minutes)))


def calculate_eta_minutes(
    rest_lat: float,
    rest_lng: float,
    dest_lat: float,
    dest_lng: float,
    prep_minutes: int,
) -> tuple[float, int, int]:
    """Return (distance_km, travel_minutes, total_eta_minutes)."""
    distance_km = round(haversine_km(rest_lat, rest_lng, dest_lat, dest_lng), 2)
    travel_minutes = calculate_travel_minutes(distance_km)
    total_eta = int(prep_minutes) + travel_minutes
    return distance_km, travel_minutes, total_eta
