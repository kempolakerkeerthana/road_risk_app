# Road Accident Severity Prediction (SafeRoad)

Backend: **FastAPI** (Python) · Database: **MySQL** · Front end: **JavaScript** (index.html) · Public link: **Render**

## Run on your laptop (Windows cmd)
1. Install Python 3.12 and MySQL Server 8 (MySQL service must be running).
2. Open cmd in this folder:  `cd path\to\this\folder`
3. Copy `.env.example` to `.env` and write your MySQL password in `DB_PASSWORD`.
4. `pip install -r requirements.txt`
5. `uvicorn main:app --port 8000`   -> wait for **App running**, open http://127.0.0.1:8000
6. Test (second window): `python test_api.py`   -> 20 of 20 passed
7. API documentation page (made by FastAPI): http://127.0.0.1:8000/docs

The database `roadsafety` and its 12 tables are created automatically (schema.sql), with sample data (seed.py).
Show the tables in MySQL with `demo_queries.sql`.

## Public link on Render (with an online MySQL such as TiDB Cloud)
- New > Web Service > connect this GitHub repo
- Runtime: **Python 3**; Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Environment variables: `PYTHON_VERSION=3.12.7`, `DB_HOST`, `DB_PORT` (4000 for TiDB), `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_SSL=true`
- Open the Render link; /health must show `"status":"ok"`. The first load on the free plan is slow (about a minute).
- Test the public link: `python test_api.py https://YOUR-APP.onrender.com`

## Files (who explains what)
| File | What it does | Member |
| --- | --- | --- |
| main.py | FastAPI app, start-up, /predict with the ML model, history, dashboard, analysis | 1 |
| alerts.py | alerts from the officer to the police station | 1 |
| incidents.py | road incidents, driver registration, driver inbox | 1 |
| traffic.py | traffic patterns and the claim check | 2 |
| route_advice.py | route advice by weather | 3 |
| locations.py, geo.py | places list, nearest area from GPS, distance formula | 4 |
| database.py, seed.py, schema.sql | MySQL connection, 12 tables, sample data | 4 |
| features.py, train_model.py, severity_model.pkl | feature code, training, saved model | 1 |
| index.html | the JavaScript web page (all screens) | shared |
| test_api.py, demo_queries.sql | 20 API checks, MySQL demo queries | shared |

## Honest notes
- Places, traffic numbers, drivers and phone numbers are SAMPLE data. The model is trained on US accident data.
- Alerts are in-app messages (real SMS needs a provider such as Twilio).
- No login page (as instructed by the faculty).
