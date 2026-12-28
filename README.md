# Spotter AI

Weather-aware truck routing: enter origin, destination, departure time,
load weight, and checkpoint spacing — get up to 3 route options with
per-checkpoint weather (wind mph, rain in/hr, snow in/hr) and risk
ratings, plus a recommended route with a plain-English reason.

- Spec docs: `spotter-devin-docs/` (read `README-START-HERE.md` first)
- Backend: Django + Django REST Framework in `backend/`
- Frontend: React + Leaflet (not built yet — Step 4)

## Setup

```bash
cd backend
python -m venv .venv && .venv/Scripts/activate   # Windows
pip install -r requirements.txt
python manage.py migrate
DEBUG=True python manage.py runserver   # DEBUG defaults to False
```

Environment variables:

| Var | Default | Notes |
|---|---|---|
| `SECRET_KEY` | ephemeral random (DEBUG/test only) | **required when `DEBUG=False` — startup fails fast without it** |
| `DEBUG` | `False` | set `DEBUG=True` for local development |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | comma-separated; `RENDER_EXTERNAL_HOSTNAME` is added automatically on Render |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` | comma-separated origins allowed to call the API (set to the Vercel URL in prod) |

## Layout

```
backend/
  spotter/        Django project (settings, urls)
  core/
    risk.py       PURE risk rules — no Django imports, fully unit tested
    routing.py    Nominatim geocode + OSRM route alternatives
    checkpoints.py haversine checkpoint interpolation + proportional ETA
    weather.py    Open-Meteo hourly forecast, nearest-hour lookup
    recommend.py  segment-mile summaries + route recommendation
    net.py        throttled HTTP helper (1 req/sec courtesy, Django cache)
    views.py      POST /api/plan
    tests/        unit tests (risk boundaries, planning math)
```

## API

`POST /api/plan`

```json
{
  "origin": "Chicago, IL",
  "destination": "Denver, CO",
  "departure_iso": "2026-12-29T08:00:00",
  "load_lb": 40000,
  "spacing_miles": 25
}
```

Returns `{routes: [{id, distance_miles, duration_minutes, geometry,
checkpoints: [{lat, lon, miles_from_start, eta_iso, wind_mph,
rain_in_hr, snow_in_hr, risk}], summary: {severe_miles, high_miles,
no_travel_miles, average_risk}}], recommended_route_id,
recommendation_reason, routes_returned, warning_if_fewer_than_3}`.
Failures return a clear JSON `{"error": "..."}` — never a crash, never
fabricated data.

`GET /api/heatmap?bbox=minLon,minLat,maxLon,maxLat&load_lb=40000`

Returns `{points: [{lat, lon, hourly_risk: [49 levels]}]}` — a grid of
at most ~120 points covering the bbox, each with risk levels for hours
0–48 (hour 0 = the hour containing "now"). Same `risk.py` rules and
load adjustments as `/api/plan`; the whole payload is cached per
bbox/load/current-hour so slider scrubbing costs zero network.

## Assumptions (per spec)

- ETA per checkpoint is proportional: `departure + (checkpoint miles /
  route miles) × duration` — constant speed, no traffic.
- Route miles are scaled so haversine distance along the geometry equals
  OSRM `distance_miles`; segment ownership splits at midpoints between
  neighbouring checkpoints, so summary miles sum exactly to route miles.
- Weather uses the nearest Open-Meteo forecast hour to each checkpoint
  ETA, in native mph/inch units (no conversion).
- OSRM `alternatives=3` may return fewer than 3 routes; the response
  discloses the real count and never fakes a third route.
- Risk rule boundaries: each band's lower bound is inclusive; rain
  `>1.00` and snow `>3.0` in/hr are no-travel (1.00 / 3.0 stay severe).
  Load rules only escalate, never downgrade worse weather.
- External calls are throttled to ~1 req/sec per host and cached
  (geocode 7d, routes 24h, weather forecasts 30min).

## Frontend

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173, proxies /api -> :8000
npm run build      # production build -> dist/
```

`VITE_API_BASE` points the app at a deployed backend (empty = same
origin / dev proxy). IBM Plex Sans/Mono via Google Fonts; Leaflet +
CARTO Positron basemap; heatmap is a canvas overlay redrawn from the
prefetched 49-hour payload — slider/play cost zero network.

## Tests & CI

GitHub Actions (`.github/workflows/tests.yml`) runs on every push/PR:
backend `manage.py check` (dev + prod modes) + `pytest core/tests`,
and a frontend `npm ci && npm run build` job.

```bash
cd backend
python -m pytest core/tests -v      # or: python manage.py test
cd ../frontend && npm run build
```

Covers every risk boundary in `03-RISK-RULES.md` plus checkpoint
interpolation, ETA math, segment-mile summaries, and recommendation
ordering.

## Live deployment

- **App:** https://spotter-ai-nine-beryl.vercel.app
- **API:** https://spotter-api-s3jc.onrender.com (`GET /api/health` → `{"status":"ok"}`)
- **Repo:** https://github.com/codemuji/spotter-ai

## Deployment

- **Backend → Render** (free): `render.yaml` blueprint at repo root —
  Python runtime, `rootDir: backend`, gunicorn, `pip install -r
  requirements.txt`. Required env: `SECRET_KEY`,
  `CORS_ALLOWED_ORIGINS=<vercel-url>` (`DEBUG` stays `False`).
- **Frontend → Vercel**: project root `frontend/`, `vercel.json`
  present. Set `VITE_API_BASE=https://<render-app>.onrender.com` in
  Vercel env vars, then set the same origin in Render's
  `CORS_ALLOWED_ORIGINS`.

## Status

- [x] Step 1 — Django skeleton + pure `risk.py` + boundary tests
- [x] Step 2 — `POST /api/plan` (routing, checkpoints, weather, recommend)
- [x] Step 3 — `GET /api/heatmap`
- [x] Step 4 — UI design + React frontend
- [x] Step 5 — deploy + README verification
