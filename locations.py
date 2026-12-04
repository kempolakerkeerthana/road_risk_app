"""Member 4: places list (state -> district -> area) and "which area is closest to my GPS position".
Table read: locations. Distances come from geo.py."""
from fastapi import APIRouter

from database import q
from geo import haversine_km

router = APIRouter(tags=["Locations"])


@router.get("/locations")
def locations():
    return q("SELECT id, state, district, area, lat, lon FROM locations ORDER BY state, district, area")


@router.get("/nearest-area")
def nearest_area(lat: float, lon: float):
    rows = q("SELECT id, state, district, area, lat, lon FROM locations")
    best = min(rows, key=lambda r: haversine_km(lat, lon, r["lat"], r["lon"]))
    d = round(haversine_km(lat, lon, best["lat"], best["lon"]), 1)
    return {**best, "distance_km": d, "outside_coverage": d > 40}
