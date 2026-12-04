"""Road Accident Severity Prediction - FastAPI (backend) + MySQL (database) + JavaScript page (index.html).
Start:  pip install -r requirements.txt   then   uvicorn main:app --port 8000
Open:   http://127.0.0.1:8000        (API documentation page: http://127.0.0.1:8000/docs)

Member 1 owns: main.py (prediction, history, dashboard), alerts.py, incidents.py"""
import json
import os
from contextlib import asynccontextmanager

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

import alerts
import features as F
import incidents
import locations
import route_advice
import traffic
import database
from database import q, ex

HERE = os.path.dirname(os.path.abspath(__file__))
model, cols = joblib.load(os.path.join(HERE, "severity_model.pkl"))     # trained model + its column order
WEATHERS = F.known(cols, "Weather_Condition_")
STATES = F.known(cols, "State_")


@asynccontextmanager
async def lifespan(app):
    try:
        database.init()                         # create the 12 tables + sample data
    except Exception as e:                      # a clear message instead of a long error
        print("\nCould not start the database:", e)
        print("Check that MySQL is running and that DB_HOST / DB_USER / DB_PASSWORD are right (see .env.example).\n")
        raise
    print("App running:  http://127.0.0.1:8000")
    yield


DESCRIPTION = """
Predicts how long a road accident would delay traffic (**Severity 1 = short delay ... 4 = long delay**)
from the time, weather, location and road features, and connects the Road Safety Officer, the traffic
police station and the drivers.

* **Prediction / Dashboard / Analysis** - the ML model and the saved predictions (MySQL).
* **Traffic** - weekday, Saturday and Sunday traffic by junction, and a driver claim check.
* **Route advice** - which route to take in rain, fog or storm.
* **Police alerts** - the officer sends alerts to a traffic police station.
* **Road alerts and drivers** - report construction, accidents or road damage; nearby drivers get a message.

The model was trained on US accident data (50,000 records). Traffic numbers, drivers and phone numbers are sample data.
"""
app = FastAPI(title="Road Accident Severity Prediction API", description=DESCRIPTION, version="3.0.0", lifespan=lifespan)
for r in (traffic.router, route_advice.router, locations.router, alerts.router, incidents.router):
    app.include_router(r)


# ---- clear error messages: the page shows the "detail" text ----
@app.exception_handler(RequestValidationError)
async def bad_input(request: Request, exc: RequestValidationError):
    e = exc.errors()[0]
    field = str(e["loc"][-1]) if e.get("loc") else "input"
    return JSONResponse(status_code=422, content={"detail": f"{field}: {e['msg']}"})


# ---- home page + health check ----
@app.get("/", include_in_schema=False)
def home():
    return FileResponse(os.path.join(HERE, "index.html"))


@app.get("/health", tags=["System"])
def health():
    q("SELECT 1")                               # proves MySQL answers
    return {"status": "ok", "database": "mysql", "model_classes": [int(c) for c in model.classes_]}


# ---- prediction (saved to MySQL unless save=0) ----
class Accident(BaseModel):
    hour: int = Field(ge=0, le=23)
    day_of_week: int = Field(ge=0, le=6)          # 0=Mon ... 6=Sun
    temperature: float
    humidity: float
    visibility: float
    state: str = Field("CA", max_length=40)
    weather: str = Field("Fair", max_length=40)
    wind_speed: float = 0
    precipitation: float = 0
    junction: int = 0
    traffic_signal: int = 0
    crossing: int = 0
    stop: int = 0
    railway: int = 0
    is_night: int = 0
    location_id: int | None = None                # area the prediction is for (optional)
    save: int = 1                                 # 0 = what-if only, do not store

    model_config = {"json_schema_extra": {"example": {
        "hour": 23, "day_of_week": 5, "temperature": 60, "humidity": 70, "visibility": 10,
        "weather": "Fog", "state": "CA", "is_night": 1, "junction": 0, "traffic_signal": 0, "save": 0}}}


@app.post("/predict", tags=["Prediction"], summary="Predict accident severity")
def predict(a: Accident):
    raw = pd.DataFrame([{
        "Hour": a.hour, "DayOfWeek": a.day_of_week, "Temperature(F)": a.temperature,
        "Humidity(%)": a.humidity, "Visibility(mi)": a.visibility,
        "Wind_Speed(mph)": a.wind_speed, "Precipitation(in)": a.precipitation,
        "Junction": a.junction, "Traffic_Signal": a.traffic_signal, "Crossing": a.crossing,
        "Stop": a.stop, "Railway": a.railway, "Is_Night": a.is_night,
        "Weather_Condition": a.weather, "State": a.state}])
    if len(a.state) != 2:
        # not a US state code (for example an Indian state): the model has no data for it,
        # so ignore location and average the score over the US locations it knows
        raw = pd.concat([raw] * len(STATES), ignore_index=True)
        raw["State"] = STATES
    x = F.prepare(raw, {}, WEATHERS, STATES, cols)          # same feature code as training
    p = model.predict_proba(x).mean(axis=0)
    probs = {int(c): round(float(v), 2) for c, v in zip(model.classes_, p)}
    out = {"severity": int(model.classes_[p.argmax()]),
           "confidence": round(float(p.max()), 2),
           "probabilities": probs,
           "high_severity_risk": round(probs.get(3, 0) + probs.get(4, 0), 2),
           "low_confidence": bool(p.max() < 0.5)}
    if a.save:
        if a.location_id and not q("SELECT 1 FROM locations WHERE id=%s", (a.location_id,)):
            raise HTTPException(400, "Unknown area")
        ex("INSERT INTO predictions(location_id,inputs,severity,confidence) VALUES (%s,%s,%s,%s)",
           (a.location_id, a.model_dump_json(), out["severity"], out["confidence"]))
    return out


# ---- read / update / delete / dashboard ----
class Note(BaseModel):
    note: str = Field(max_length=255)


@app.get("/history", tags=["Dashboard"])
def history():
    rows = q("""SELECT p.id, p.inputs, p.severity, p.confidence, p.note, p.created, l.area, l.district
                FROM predictions p LEFT JOIN locations l ON l.id = p.location_id
                ORDER BY p.id DESC""")
    return [{"id": r["id"], "inputs": json.loads(r["inputs"]), "severity": r["severity"], "confidence": r["confidence"],
             "note": r["note"], "created": r["created"], "area": r["area"], "district": r["district"]} for r in rows]


@app.put("/history/{hid}", tags=["Dashboard"])
def update_note(hid: int, n: Note):
    ex("UPDATE predictions SET note=%s WHERE id=%s", (n.note, hid))
    return {"message": "Updated"}


@app.delete("/history/{hid}", tags=["Dashboard"])
def delete_prediction(hid: int):
    ex("DELETE FROM predictions WHERE id=%s", (hid,))
    return {"message": "Deleted"}


@app.get("/stats", tags=["Dashboard"])
def stats():
    rows = q("SELECT severity, COUNT(*) AS n FROM predictions GROUP BY severity")
    return {"by_severity": {r["severity"]: r["n"] for r in rows}}


# ---- analysis page data (made by train_model.py from the notebook's analysis) ----
@app.get("/analysis", tags=["Analysis"])
def analysis():
    path = os.path.join(HERE, "analysis.json")
    if not os.path.exists(path):
        raise HTTPException(404, "Run train_model.py first")
    return json.load(open(path))
