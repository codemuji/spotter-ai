"""Open-Meteo hourly forecasts: wind mph, rain in/hr, snow in/hr.

Units are requested natively (mph / inch) — no conversion. Forecasts are
fetched for batches of coordinates and cached per rounded lat/lon.
"""

import logging
from datetime import datetime, timedelta, timezone

from django.core.cache import cache

from core.errors import PlanError
from core.net import cache_key_for, get_json

logger = logging.getLogger(__name__)

OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
# Fallback route: Vercel serverless proxy to the same API. Render's
# shared egress IP gets tarpitted by Open-Meteo's free tier; Vercel
# function IPs are clean. Same response shape, different egress.
OPEN_METEO_PROXY = (
    "https://spotter-ai-nine-beryl.vercel.app/api/openmeteo"
)
FORECAST_TTL = 60 * 60
MAX_FORECAST_DAYS = 16
# One request covers a full heatmap grid — minimizes calls against the
# free-tier rate limit.
CHUNK_SIZE = 120
_COORD_DECIMALS = 3


def coord_key(lat, lon):
    return (round(lat, _COORD_DECIMALS), round(lon, _COORD_DECIMALS))


def _coord_store_key(lat, lon, forecast_days):
    """Per-coordinate cache key on rounded coords (jitter-proof)."""
    return f"wx1:{lat:.3f},{lon:.3f}:{forecast_days}"


def _parse_iso(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


def _hourly_to_forecast(hourly):
    times = hourly.get("time") or []
    wind = hourly.get("wind_speed_10m") or []
    rain = hourly.get("rain") or []
    snow = hourly.get("snowfall") or []
    n = min(len(times), len(wind), len(rain), len(snow))
    return {
        "times": [_parse_iso(t) for t in times[:n]],
        "wind": [v if v is not None else 0.0 for v in wind[:n]],
        "rain": [v if v is not None else 0.0 for v in rain[:n]],
        "snow": [v if v is not None else 0.0 for v in snow[:n]],
    }


def fetch_forecasts(points, earliest, latest):
    """Fetch hourly forecasts for unique points covering [earliest, latest].

    `points`: iterable of (lat, lon). Returns {(lat, lon): forecast} where
    forecast = {"times": [datetime], "wind": [...], "rain": [...],
    "snow": [...]} with None values coerced to 0.0.

    Each coordinate is cached individually (rounded to ~110 m) so repeat
    or overlapping requests reuse forecasts instead of re-calling
    Open-Meteo — the main defence against its rate limit.
    """
    unique = []
    seen = set()
    for lat, lon in points:
        key = coord_key(lat, lon)
        if key not in seen:
            seen.add(key)
            unique.append((lat, lon))
    if not unique:
        return {}

    now = datetime.now(timezone.utc)
    horizon = latest + timedelta(days=1)
    days_needed = max(1, (horizon - now).days + 1)
    if horizon > now + timedelta(days=MAX_FORECAST_DAYS):
        raise PlanError(
            "weather",
            "trip extends beyond the 16-day forecast horizon",
        )
    forecast_days = min(days_needed, MAX_FORECAST_DAYS)

    forecasts = {}
    missing = []
    for lat, lon in unique:
        ck = coord_key(lat, lon)
        raw = cache.get(
            cache_key_for(_coord_store_key(lat, lon, forecast_days))
        )
        if raw is not None:
            forecasts[ck] = _hourly_to_forecast(raw)
        else:
            missing.append((lat, lon))

    for start in range(0, len(missing), CHUNK_SIZE):
        chunk = missing[start : start + CHUNK_SIZE]
        lats = ",".join(f"{lat:.6f}" for lat, _ in chunk)
        lons = ",".join(f"{lon:.6f}" for _, lon in chunk)
        params = {
            "latitude": lats,
            "longitude": lons,
            "hourly": "wind_speed_10m,rain,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "snowfall_unit": "inch",
            "timezone": "GMT",
            "forecast_days": forecast_days,
        }
        data = None
        last_exc = None
        for base in (OPEN_METEO, OPEN_METEO_PROXY):
            try:
                data = get_json(base, params=params)
                break
            except Exception as exc:
                last_exc = exc
                logger.info("forecast fetch via %s failed: %r", base, exc)
        if data is None:
            # Never leak upstream URLs/params into the client response.
            logger.warning("all forecast sources failed: %r", last_exc)
            raise PlanError(
                "weather",
                "weather service is busy or unavailable — "
                "please try again in a moment",
            )

        # Multi-location requests return a list aligned with the input
        # order; single-location returns a bare object.
        items = data if isinstance(data, list) else [data]
        if len(items) != len(chunk):
            raise PlanError(
                "weather", "weather service returned unexpected results"
            )
        for (lat, lon), item in zip(chunk, items):
            hourly = item.get("hourly") or {}
            store_key = cache_key_for(
                _coord_store_key(lat, lon, forecast_days)
            )
            cache.set(store_key, hourly, FORECAST_TTL)
            forecasts[coord_key(lat, lon)] = _hourly_to_forecast(hourly)
    return forecasts


def weather_at(forecast, eta):
    """Nearest forecast hour to `eta` -> (wind_mph, rain, snow)."""
    times = forecast["times"]
    if not times:
        raise PlanError("weather", "empty forecast for checkpoint")
    idx = min(
        range(len(times)),
        key=lambda i: abs((times[i] - eta).total_seconds()),
    )
    return (
        float(forecast["wind"][idx]),
        float(forecast["rain"][idx]),
        float(forecast["snow"][idx]),
    )
