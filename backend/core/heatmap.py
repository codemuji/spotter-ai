"""GET /api/heatmap — corridor risk grid, 49 hourly risk levels per point.

The frontend recolours any hour 0-48 purely from this payload (zero
network on slider moves). Points are capped at ~120 over the bbox and
the whole response is cached per bbox/load/current-hour.
"""

import math
from bisect import bisect_right
from datetime import datetime, timedelta, timezone

from django.core.cache import cache

from core.errors import PlanError
from core.net import cache_key_for
from core.risk import assess_risk
from core.weather import coord_key, fetch_forecasts

GRID_CAP = 120
HOURS = 49
HEATMAP_TTL = 3600
# Last-good payload per corridor survives upstream outages so the demo
# keeps working (flagged stale) instead of erroring.
HEATMAP_STALE_TTL = 6 * 3600


def grid_points(bbox, cap=GRID_CAP):
    """Evenly spaced lat/lon grid inside bbox, at most `cap` points."""
    min_lon, min_lat, max_lon, max_lat = bbox
    lon_span = max_lon - min_lon
    lat_span = max_lat - min_lat
    if lon_span <= 0 or lat_span <= 0:
        raise PlanError(
            "validation",
            "bbox must have minLon < maxLon and minLat < maxLat",
            status=400,
        )

    aspect = lon_span / lat_span
    # Cap columns BEFORE allocating so extreme aspects can never produce
    # an empty or oversized grid: cols <= cap guarantees rows >= 1 and
    # rows * cols <= cap.
    cols = min(cap, max(1, math.ceil(math.sqrt(cap * aspect))))
    rows = max(1, cap // cols)

    lons = [
        min_lon + lon_span * i / (cols - 1) if cols > 1 else (min_lon + max_lon) / 2
        for i in range(cols)
    ]
    lats = [
        min_lat + lat_span * i / (rows - 1) if rows > 1 else (min_lat + max_lat) / 2
        for i in range(rows)
    ]
    return [(lat, lon) for lat in lats for lon in lons]


def parse_bbox(value):
    """Parse 'minLon,minLat,maxLon,maxLat' into floats with range checks."""
    if not value:
        raise PlanError("validation", "bbox is required", status=400)
    try:
        parts = [float(p) for p in str(value).split(",")]
    except ValueError:
        raise PlanError(
            "validation",
            "bbox must be 'minLon,minLat,maxLon,maxLat'",
            status=400,
        )
    if len(parts) != 4:
        raise PlanError(
            "validation",
            "bbox must have exactly 4 comma-separated numbers",
            status=400,
        )
    min_lon, min_lat, max_lon, max_lat = parts
    if not (-180 <= min_lon <= 180 and -180 <= max_lon <= 180):
        raise PlanError("validation", "longitude out of range", status=400)
    if not (-90 <= min_lat <= 90 and -90 <= max_lat <= 90):
        raise PlanError("validation", "latitude out of range", status=400)
    if min_lon >= max_lon or min_lat >= max_lat:
        raise PlanError(
            "validation",
            "bbox requires minLon < maxLon and minLat < maxLat",
            status=400,
        )
    return min_lon, min_lat, max_lon, max_lat


def hourly_risks(forecast, now, count=HOURS, load_lb=0.0):
    """Risk level per forecast hour, hour 0 = the hour containing `now`.

    Pads with the last available hour if the forecast runs short so the
    payload always contains exactly `count` entries.
    """
    times = forecast["times"]
    if not times:
        raise PlanError("weather", "empty forecast for grid point")
    start = max(bisect_right(times, now) - 1, 0)
    last = len(times) - 1
    risks = []
    for i in range(count):
        idx = min(start + i, last)
        risks.append(
            assess_risk(
                forecast["wind"][idx],
                forecast["rain"][idx],
                forecast["snow"][idx],
                load_lb,
            )
        )
    return risks


def build_heatmap(bbox, load_lb):
    """Return {points: [{lat, lon, hourly_risk: [49 levels]}]}."""
    now = datetime.now(timezone.utc)
    hour_key = now.strftime("%Y%m%d%H")
    # Round bbox + load into the key so trivially jittered requests share
    # one cache entry instead of stampeding the forecast API.
    key_bbox = ",".join(f"{v:.4f}" for v in bbox)
    cache_key = cache_key_for(
        f"heatmap:{key_bbox}:{load_lb:.2f}:{hour_key}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    last_key = cache_key_for(f"heatmap:last:{key_bbox}:{load_lb:.2f}")
    try:
        points = grid_points(bbox)
        forecasts = fetch_forecasts(
            points, now, now + timedelta(hours=HOURS)
        )
        payload = {
            "generated_at": now.isoformat(),
            "points": [
                {
                    "lat": round(lat, 5),
                    "lon": round(lon, 5),
                    "hourly_risk": hourly_risks(
                        forecasts[coord_key(lat, lon)],
                        now,
                        load_lb=load_lb,
                    ),
                }
                for lat, lon in points
            ],
        }
    except PlanError:
        stale = cache.get(last_key)
        if stale is not None:
            return {
                **stale,
                "stale": True,
                "stale_note": (
                    "live weather unavailable — showing the last "
                    "cached forecast for this corridor"
                ),
            }
        raise

    cache.set(cache_key, payload, HEATMAP_TTL)
    cache.set(last_key, payload, HEATMAP_STALE_TTL)
    return payload
