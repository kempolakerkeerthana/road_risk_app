"""Member 2: traffic patterns (weekday / Saturday / Sunday) and the driver claim check.
Tables read: traffic_records + junctions + locations (joined), and claims."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from database import q, ex

router = APIRouter(tags=["Traffic"])
DAYS = ["Weekday", "Saturday", "Sunday"]


@router.get("/junctions")
def junctions(location_id: int):
    return q("SELECT id, name FROM junctions WHERE location_id=%s ORDER BY id", (location_id,))


@router.get("/traffic")
def traffic(junction_id: int):
    rows = q("""SELECT j.name AS junction, l.area, l.district, t.day_type, t.`hour` AS hr, t.avg_delay_min AS delay
                FROM traffic_records t
                JOIN junctions j ON j.id = t.junction_id
                JOIN locations l ON l.id = j.location_id
                WHERE t.junction_id=%s ORDER BY t.day_type, t.`hour`""", (junction_id,))
    if not rows:
        raise HTTPException(404, "Junction not found")
    series = {d: [0] * 24 for d in DAYS}
    for r in rows:
        series[r["day_type"]][r["hr"]] = r["delay"]
    summary = {}
    for d in DAYS:
        peak = max(range(24), key=lambda h: series[d][h])          # hour with the longest delay
        summary[d] = {"peak_hour": peak, "peak_delay": series[d][peak], "average": round(sum(series[d]) / 24, 1)}
    return {"junction": rows[0]["junction"], "area": rows[0]["area"], "district": rows[0]["district"],
            "series": series, "summary": summary}


class Claim(BaseModel):
    junction_id: int
    driver: str = Field(min_length=2, max_length=80)
    day_type: str
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=0, le=23)
    claimed_delay_min: float = Field(ge=0)


@router.post("/claims")
def check_claim(c: Claim):
    if c.day_type not in DAYS or c.end_hour < c.start_hour:
        raise HTTPException(400, "Check the day type and the hours")
    row = q("""SELECT AVG(avg_delay_min) AS t FROM traffic_records
               WHERE junction_id=%s AND day_type=%s AND `hour` BETWEEN %s AND %s""",
            (c.junction_id, c.day_type, c.start_hour, c.end_hour))[0]
    if row["t"] is None:
        raise HTTPException(404, "Junction not found")
    typical = round(row["t"], 1)
    # a claimed delay up to 1.5 x the typical delay (+3 min) is accepted as consistent
    ok = c.claimed_delay_min <= typical * 1.5 + 3
    verdict = "Consistent with typical traffic" if ok else "Higher than typical traffic - verify the claim"
    ex("""INSERT INTO claims(junction_id,driver,day_type,start_hour,end_hour,claimed_delay_min,typical_delay_min,verdict)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
       (c.junction_id, c.driver, c.day_type, c.start_hour, c.end_hour, c.claimed_delay_min, typical, verdict))
    return {"typical_delay_min": typical, "claimed_delay_min": c.claimed_delay_min, "verdict": verdict, "consistent": ok}


@router.get("/claims")
def list_claims():
    return q("""SELECT c.id, c.driver, j.name AS junction, l.area, c.day_type, c.start_hour, c.end_hour,
                       c.claimed_delay_min AS claimed, c.typical_delay_min AS typical, c.verdict, c.created
                FROM claims c JOIN junctions j ON j.id = c.junction_id
                JOIN locations l ON l.id = j.location_id ORDER BY c.id DESC""")


@router.delete("/claims/{cid}")
def delete_claim(cid: int):
    ex("DELETE FROM claims WHERE id=%s", (cid,))
    return {"message": "Deleted"}
