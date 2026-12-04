"""Member 3: weather based route advice.
Tables read: route_options + locations + weather_rules (joined in one query). Does not use the ML model."""
from fastapi import APIRouter, HTTPException

from database import q

router = APIRouter(tags=["Route advice"])


@router.get("/weather-types")
def weather_types():
    return [r["weather"] for r in q("SELECT weather FROM weather_rules ORDER BY id")]


@router.get("/route-advice")
def route_advice(location_id: int, weather: str):
    rows = q("""SELECT l.area, l.district, r.route_name, r.via, r.is_main, r.waterlogging_prone,
                       r.extra_minutes, w.avoid_prone, w.advice
                FROM route_options r
                JOIN locations l ON l.id = r.location_id
                JOIN weather_rules w ON w.weather = %s
                WHERE r.location_id = %s ORDER BY r.is_main DESC, r.extra_minutes""", (weather, location_id))
    if not rows:
        raise HTTPException(404, "Unknown location or weather")
    # Avoid = the weather rule says avoid prone roads AND this road is water-logging prone
    routes = [{"route": r["route_name"], "via": r["via"], "is_main": bool(r["is_main"]),
               "extra_minutes": r["extra_minutes"], "waterlogging_prone": bool(r["waterlogging_prone"]),
               "status": "Avoid" if r["avoid_prone"] and r["waterlogging_prone"] else "OK"} for r in rows]
    ok = [r for r in routes if r["status"] == "OK"]
    best = min(ok, key=lambda r: r["extra_minutes"])["route"] if ok else "No safe route - wait for the weather to improve"
    return {"area": rows[0]["area"], "district": rows[0]["district"], "weather": weather,
            "advice": rows[0]["advice"], "recommended": best, "routes": routes}
