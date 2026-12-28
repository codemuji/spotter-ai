"""Orchestration for POST /api/plan."""

from datetime import datetime, timezone

from core.checkpoints import (
    METERS_PER_MILE,
    checkpoints_for_route,
    eta_for_checkpoint,
)
from core.errors import PlanError
from core.recommend import rank_routes, summarize_checkpoints
from core.risk import assess_risk
from core.routing import geocode, get_routes
from core.weather import fetch_forecasts, weather_at


def parse_departure(value):
    """Parse ISO-8601 departure; naive values are treated as UTC."""
    if not value:
        raise PlanError(
            "validation", "departure_iso is required", status=400
        )
    try:
        text = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
    except ValueError:
        raise PlanError(
            "validation",
            f"departure_iso is not valid ISO-8601: {value!r}",
            status=400,
        )
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_request(data):
    origin = (data.get("origin") or "").strip()
    destination = (data.get("destination") or "").strip()
    if not origin or not destination:
        raise PlanError(
            "validation", "origin and destination are required", status=400
        )
    departure = parse_departure(data.get("departure_iso"))
    try:
        load_lb = float(data.get("load_lb"))
    except (TypeError, ValueError):
        raise PlanError(
            "validation", "load_lb must be a number", status=400
        )
    if load_lb < 0:
        raise PlanError(
            "validation", "load_lb must be >= 0", status=400
        )
    try:
        spacing = float(data.get("spacing_miles"))
    except (TypeError, ValueError):
        raise PlanError(
            "validation", "spacing_miles must be a number", status=400
        )
    if spacing <= 0:
        raise PlanError(
            "validation", "spacing_miles must be > 0", status=400
        )
    return origin, destination, departure, load_lb, spacing


def plan_trip(origin, destination, departure, load_lb, spacing_miles):
    origin_ll = geocode(origin)
    dest_ll = geocode(destination)
    raw_routes = get_routes(origin_ll, dest_ll)

    # Build checkpoint skeletons (positions + ETAs) for every route.
    skeletons = []
    weather_points = []
    for idx, route in enumerate(raw_routes, start=1):
        distance_miles = route["distance"] / METERS_PER_MILE
        duration_seconds = route["duration"]
        cps = checkpoints_for_route(
            route["geometry"], distance_miles, spacing_miles
        )
        for cp in cps:
            eta = eta_for_checkpoint(
                departure,
                cp["miles_from_start"],
                distance_miles,
                duration_seconds,
            )
            cp["eta"] = eta
            weather_points.append((cp["lat"], cp["lon"]))
        skeletons.append(
            {
                "id": f"route-{idx}",
                "distance_miles": round(distance_miles, 2),
                "duration_minutes": round(duration_seconds / 60, 1),
                "geometry": route["geometry"],
                "_distance_miles": distance_miles,
                "_duration_seconds": duration_seconds,
                "checkpoints": cps,
            }
        )

    # One batched forecast fetch covers every checkpoint on every route.
    all_etas = [cp["eta"] for s in skeletons for cp in s["checkpoints"]]
    forecasts = fetch_forecasts(
        weather_points,
        min(all_etas) if all_etas else departure,
        max(all_etas) if all_etas else departure,
    )

    routes = []
    for skel in skeletons:
        checkpoints = []
        for cp in skel["checkpoints"]:
            key = (
                round(cp["lat"], 3),
                round(cp["lon"], 3),
            )
            wind, rain, snow = weather_at(forecasts[key], cp["eta"])
            risk = assess_risk(wind, rain, snow, load_lb)
            checkpoints.append(
                {
                    "lat": cp["lat"],
                    "lon": cp["lon"],
                    "miles_from_start": cp["miles_from_start"],
                    "eta_iso": cp["eta"].isoformat(),
                    "wind_mph": round(wind, 1),
                    "rain_in_hr": round(rain, 3),
                    "snow_in_hr": round(snow, 3),
                    "risk": risk,
                }
            )
        summary = summarize_checkpoints(
            checkpoints, skel["_distance_miles"]
        )
        routes.append(
            {
                "id": skel["id"],
                "distance_miles": skel["distance_miles"],
                "duration_minutes": skel["duration_minutes"],
                "geometry": skel["geometry"],
                "checkpoints": checkpoints,
                "summary": summary,
            }
        )

    ordered, recommended, reason = rank_routes(routes)
    routes_returned = len(ordered)
    warning = (
        None
        if routes_returned >= 3
        else (
            f"Only {routes_returned} route option(s) returned by the "
            "routing service (fewer than 3 available for this pair)."
        )
    )
    return {
        "routes": ordered,
        "recommended_route_id": (
            recommended["id"] if recommended else None
        ),
        "recommendation_reason": reason,
        "routes_returned": routes_returned,
        "warning_if_fewer_than_3": warning,
    }
