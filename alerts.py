"""Member 1: alerts from the Road Safety Officer to a traffic police station.
Tables read: alerts + junctions + locations + police_stations (4 tables joined)."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from database import q, ex

router = APIRouter(tags=["Police alerts"])
STATUSES = ["Sent", "Acknowledged", "Cleared"]


@router.get("/stations")
def stations():
    return q("""SELECT s.id, s.name, l.area, l.district FROM police_stations s
                JOIN locations l ON l.id = s.location_id ORDER BY s.id""")


class Alert(BaseModel):
    junction_id: int
    priority: str = "High"
    message: str = Field(min_length=3, max_length=500)


@router.post("/alerts")
def send_alert(a: Alert):
    if a.priority not in ("High", "Medium", "Low"):
        raise HTTPException(400, "Priority must be High, Medium or Low")
    st = q("SELECT s.id, s.name FROM junctions j JOIN police_stations s ON s.location_id = j.location_id WHERE j.id=%s", (a.junction_id,))
    if not st:
        raise HTTPException(404, "No police station found for this junction")
    ex("INSERT INTO alerts(junction_id,station_id,priority,message) VALUES (%s,%s,%s,%s)",
       (a.junction_id, st[0]["id"], a.priority, a.message))
    return {"message": "Alert sent", "station": st[0]["name"]}


@router.get("/alerts")
def station_alerts(station_id: int):
    return q("""SELECT a.id, j.name AS junction, l.area, s.name AS station, a.priority, a.message, a.status, a.created
                FROM alerts a
                JOIN junctions j ON j.id = a.junction_id
                JOIN locations l ON l.id = j.location_id
                JOIN police_stations s ON s.id = a.station_id
                WHERE a.station_id=%s ORDER BY a.id DESC""", (station_id,))


class Status(BaseModel):
    status: str


@router.put("/alerts/{aid}")
def update_alert(aid: int, s: Status):
    if s.status not in STATUSES:
        raise HTTPException(400, "Status must be Sent, Acknowledged or Cleared")
    ex("UPDATE alerts SET status=%s WHERE id=%s", (s.status, aid))
    return {"message": "Updated"}


@router.delete("/alerts/{aid}")
def delete_alert(aid: int):
    ex("DELETE FROM alerts WHERE id=%s", (aid,))
    return {"message": "Deleted"}
