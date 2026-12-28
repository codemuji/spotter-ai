"""Checkpoint placement and ETA along a route geometry.

Checkpoints sit every `spacing_miles` of route distance (plus the route
end). Positions are interpolated along the LineString using cumulative
haversine distances; miles are scaled so the geometry total equals the
OSRM-reported route distance, keeping summaries consistent.
"""

import math
from bisect import bisect_right

EARTH_RADIUS_MILES = 3958.7613
METERS_PER_MILE = 1609.344


def haversine_miles(lat1, lon1, lat2, lon2):
    """Great-circle distance in statute miles."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def _cumulative_miles(coordinates):
    """Cumulative haversine miles at each vertex of a GeoJSON LineString."""
    cumulative = [0.0]
    for (lon1, lat1), (lon2, lat2) in zip(coordinates, coordinates[1:]):
        cumulative.append(
            cumulative[-1] + haversine_miles(lat1, lon1, lat2, lon2)
        )
    return cumulative


def _point_at_distance(coordinates, cumulative, raw_miles):
    """Interpolate lat/lon at `raw_miles` along the geometry."""
    idx = bisect_right(cumulative, raw_miles) - 1
    idx = min(max(idx, 0), len(coordinates) - 2)
    seg_len = cumulative[idx + 1] - cumulative[idx]
    frac = 0.0 if seg_len <= 0 else (raw_miles - cumulative[idx]) / seg_len
    frac = min(max(frac, 0.0), 1.0)
    (lon1, lat1), (lon2, lat2) = coordinates[idx], coordinates[idx + 1]
    return {
        "lat": lat1 + frac * (lat2 - lat1),
        "lon": lon1 + frac * (lon2 - lon1),
    }


def checkpoints_for_route(geometry, distance_miles, spacing_miles):
    """Return checkpoints every spacing_miles, scaled to route distance.

    Each item: {lat, lon, miles_from_start}. The route end is always
    included so summaries cover the full distance.
    """
    coordinates = geometry.get("coordinates") or []
    if len(coordinates) < 2 or distance_miles <= 0 or spacing_miles <= 0:
        return []

    cumulative = _cumulative_miles(coordinates)
    total_raw = cumulative[-1]
    if total_raw <= 0:
        return []

    # Scale so geometry miles == OSRM route miles.
    scale = distance_miles / total_raw

    targets = []
    pos = spacing_miles
    eps = 1e-6
    while pos < distance_miles - eps:
        targets.append(pos)
        pos += spacing_miles
    if not targets or distance_miles - targets[-1] > eps:
        targets.append(distance_miles)

    checkpoints = []
    for miles in targets:
        raw = miles / scale
        point = _point_at_distance(coordinates, cumulative, raw)
        checkpoints.append(
            {
                "lat": round(point["lat"], 6),
                "lon": round(point["lon"], 6),
                "miles_from_start": round(miles, 2),
            }
        )
    return checkpoints


def eta_for_checkpoint(departure, miles_from_start, distance_miles, duration_seconds):
    """Proportional ETA: departure + (miles / route miles) * duration."""
    from datetime import timedelta

    if distance_miles <= 0:
        return departure
    fraction = min(miles_from_start / distance_miles, 1.0)
    return departure + timedelta(seconds=duration_seconds * fraction)
