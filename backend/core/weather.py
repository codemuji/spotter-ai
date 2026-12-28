"""Open-Meteo hourly forecasts: wind mph, rain in/hr, snow in/hr.

Units are requested natively (mph / inch) — no conversion. Forecasts are
fetched for batches of coordinates and cached per rounded lat/lon.
"""

from datetime import datetime, timedelta, timezone

from core.errors import PlanError
from core.net import get_json

OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
FORECAST_TTL = 30 * 60
MAX_FORECAST_DAYS = 16
CHUNK_SIZE = 50
_COORD_DECIMALS = 3


def coord_key(lat, lon):
    return (round(lat, _COORD_DECIMALS), round(lon, _COORD_DECIMALS))


def _parse_iso(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


def fetch_forecasts(points, earliest, latest):
    """Fetch hourly forecasts for unique points covering [earliest, latest].

    `points`: iterable of (lat, lon). Returns {(lat, lon): forecast} where
    forecast = {"times": [datetime], "wind": [...], "rain": [...],
    "snow": [...]} with None values coerced to 0.0.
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
    for start in range(0, len(unique), CHUNK_SIZE):
        chunk = unique[start : start + CHUNK_SIZE]
        lats = ",".join(f"{lat:.6f}" for lat, _ in chunk)
        lons = ",".join(f"{lon:.6f}" for _, lon in chunk)
        # Cache key uses rounded coords so jittered duplicates share one
        # forecast entry (and one throttled upstream call).
        key_parts = ";".join(
            f"{coord_key(lat, lon)[0]},{coord_key(lat, lon)[1]}"
            for lat, lon in chunk
        )
        cache_key = f"wx:{key_parts}|{forecast_days}"
        try:
            data = get_json(
                OPEN_METEO,
                params={
                    "latitude": lats,
                    "longitude": lons,
                    "hourly": "wind_speed_10m,rain,snowfall",
                    "wind_speed_unit": "mph",
                    "precipitation_unit": "inch",
                    "snowfall_unit": "inch",
                    "timezone": "GMT",
                    "forecast_days": forecast_days,
                },
                cache_key=cache_key,
                cache_ttl=FORECAST_TTL,
            )
        except Exception as exc:
            raise PlanError(
                "weather", f"weather service unavailable: {exc}"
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
            times = hourly.get("time") or []
            wind = hourly.get("wind_speed_10m") or []
            rain = hourly.get("rain") or []
            snow = hourly.get("snowfall") or []
            n = min(len(times), len(wind), len(rain), len(snow))
            forecasts[coord_key(lat, lon)] = {
                "times": [_parse_iso(t) for t in times[:n]],
                "wind": [v if v is not None else 0.0 for v in wind[:n]],
                "rain": [v if v is not None else 0.0 for v in rain[:n]],
                "snow": [v if v is not None else 0.0 for v in snow[:n]],
            }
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
