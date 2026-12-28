"""Geocoding (Nominatim) and route alternatives (OSRM).

Both providers are free/no-key. Responses are cached; calls are
throttled to ~1 req/sec per host by core.net.
"""

import logging

from core.errors import PlanError
from core.net import get_json

logger = logging.getLogger(__name__)

NOMINATIM_SEARCH = "https://nominatim.openstreetmap.org/search"
OSRM_ROUTE = (
    "https://router.project-osrm.org/route/v1/driving/{coords}"
)

GEOCODE_TTL = 7 * 24 * 3600
ROUTE_TTL = 24 * 3600
MAX_ROUTES = 3

_NOMINATIM_HEADERS = {
    "User-Agent": "spotter-ai/1.0 (weather-aware truck routing assessment)"
}


def geocode(query):
    """Return (lat, lon) for a free-text place query."""
    cache_key = "geocode:" + " ".join(query.lower().split())
    try:
        results = get_json(
            NOMINATIM_SEARCH,
            params={"q": query, "format": "json", "limit": 1},
            headers=_NOMINATIM_HEADERS,
            cache_key=cache_key,
            cache_ttl=GEOCODE_TTL,
        )
    except Exception as exc:
        # Never leak upstream URLs/params into the client response.
        logger.warning("geocode failed for %r: %r", query, exc)
        raise PlanError(
            "geocode", "geocoding service unavailable — please try again"
        )

    if not results:
        raise PlanError(
            "geocode", f"could not find a location for '{query}'", status=400
        )
    return float(results[0]["lat"]), float(results[0]["lon"])


def get_routes(origin_ll, dest_ll):
    """Return up to MAX_ROUTES OSRM route dicts (GeoJSON, meters, seconds)."""
    coords = f"{origin_ll[1]},{origin_ll[0]};{dest_ll[1]},{dest_ll[0]}"
    cache_key = f"osrm:{coords}"
    try:
        data = get_json(
            OSRM_ROUTE.format(coords=coords),
            params={
                "alternatives": MAX_ROUTES,
                "geometries": "geojson",
                "overview": "full",
                "steps": "false",
            },
            cache_key=cache_key,
            cache_ttl=ROUTE_TTL,
        )
    except Exception as exc:
        logger.warning("osrm route request failed: %r", exc)
        raise PlanError(
            "routing", "routing service unavailable — please try again"
        )

    if data.get("code") != "Ok" or not data.get("routes"):
        raise PlanError(
            "routing",
            f"no route found between the locations "
            f"(osrm code: {data.get('code', 'unknown')})",
            status=400,
        )
    return data["routes"][:MAX_ROUTES]
