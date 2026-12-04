"""Member 1: road incidents (construction, accident, road damage) and the driver inbox.
When an incident is reported, every registered driver whose home area is within RADIUS_KM gets a message.
Messages are stored in the app (in-app inbox); real SMS would need an SMS provider such as Twilio.
Tables read: incidents, junctions, locations, drivers, driver_messages."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from database import q, ex
from geo import haversine_km

router = APIRouter(tags=["Road alerts and drivers"])
KINDS = ["Construction", "Accident", "Road damage"]
RADIUS_KM = 8
TIPS = {"Construction": "Expect delays and take another route if you can.",
        "Accident": "Drive carefully and expect long delays.",
        "Road damage": "Slow down and watch for damage on the road."}


def notify(incident_id, junction_id, kind, description, cleared=False):
    """Write a message for every driver within RADIUS_KM of the junction; returns how many."""
    j = q("SELECT j.name, l.area, j.lat, j.lon FROM junctions j JOIN locations l ON l.id=j.location_id WHERE j.id=%s", (junction_id,))[0]
    n = 0
    for d in q("SELECT d.id, l.lat, l.lon FROM drivers d JOIN locations l ON l.id = d.location_id"):
        km = haversine_km(j["lat"], j["lon"], d["lat"], d["lon"])
        if km > RADIUS_KM:
            continue
        if cleared:
            text = f"CLEARED: {kind} at {j['name']} ({j['area']}). The road is open again."
        else:
            text = f"{kind.upper()} at {j['name']} ({j['area']}): {description}. {km:.1f} km from your area. {TIPS[kind]}"
        ex("INSERT INTO driver_messages(driver_id,incident_id,`text`) VALUES (%s,%s,%s)", (d["id"], incident_id, text))
        n += 1
    return n


class Incident(BaseModel):
    junction_id: int
    kind: str
    description: str = Field(min_length=3, max_length=500)
    reporter: str = Field("Road Safety Officer", max_length=80)


@router.post("/incidents")
def report_incident(i: Incident):
    if i.kind not in KINDS:
        raise HTTPException(400, "kind must be Construction, Accident or Road damage")
    if not q("SELECT 1 FROM junctions WHERE id=%s", (i.junction_id,)):
        raise HTTPException(404, "Unknown junction")
    iid = ex("INSERT INTO incidents(junction_id,kind,description,reporter) VALUES (%s,%s,%s,%s)",
             (i.junction_id, i.kind, i.description, i.reporter))
    return {"incident_id": iid, "drivers_notified": notify(iid, i.junction_id, i.kind, i.description)}


@router.get("/incidents")
def list_incidents(status: str = "Active"):
    return q("""SELECT i.id, i.kind, i.description, i.reporter, i.status, i.created, j.name AS junction, l.area, j.lat, j.lon
                FROM incidents i JOIN junctions j ON j.id = i.junction_id JOIN locations l ON l.id = j.location_id
                WHERE i.status=%s ORDER BY i.id DESC""", (status,))


@router.put("/incidents/{iid}/clear")
def clear_incident(iid: int):
    rows = q("SELECT junction_id, kind, description, status FROM incidents WHERE id=%s", (iid,))
    if not rows:
        raise HTTPException(404, "Unknown incident")
    r, n = rows[0], 0
    if r["status"] == "Active":
        ex("UPDATE incidents SET status='Cleared' WHERE id=%s", (iid,))
        n = notify(iid, r["junction_id"], r["kind"], r["description"], cleared=True)
    return {"message": "Cleared", "drivers_notified": n}


@router.get("/drivers")
def drivers():
    return q("SELECT d.id, d.name, d.phone, d.vehicle, l.area FROM drivers d JOIN locations l ON l.id = d.location_id ORDER BY d.id")


class Driver(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=10, max_length=15)
    vehicle: str = Field("", max_length=30)
    location_id: int


@router.post("/drivers")
def register_driver(d: Driver):
    if not d.phone.isdigit():
        raise HTTPException(400, "Phone must contain digits only")
    if not q("SELECT 1 FROM locations WHERE id=%s", (d.location_id,)):
        raise HTTPException(404, "Unknown area")
    return {"id": ex("INSERT INTO drivers(name,phone,vehicle,location_id) VALUES (%s,%s,%s,%s)",
                     (d.name, d.phone, d.vehicle, d.location_id))}


@router.get("/messages")
def messages(driver_id: int):
    msgs = q("""SELECT m.id, m.`text` AS text, m.status, m.created, i.kind, j.name AS junction, l.area
                FROM driver_messages m
                JOIN incidents i ON i.id = m.incident_id
                JOIN junctions j ON j.id = i.junction_id
                JOIN locations l ON l.id = j.location_id
                WHERE m.driver_id=%s ORDER BY m.id DESC""", (driver_id,))
    return {"unread": sum(1 for m in msgs if m["status"] == "Unread"), "messages": msgs}


@router.put("/messages/{mid}/read")
def mark_read(mid: int):
    ex("UPDATE driver_messages SET status='Read' WHERE id=%s", (mid,))
    return {"message": "Updated"}


@router.delete("/messages/{mid}")
def delete_message(mid: int):
    ex("DELETE FROM driver_messages WHERE id=%s", (mid,))
    return {"message": "Deleted"}
