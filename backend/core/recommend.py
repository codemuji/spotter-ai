"""Route summaries and recommendation, per 02-ARCHITECTURE.md.

Each checkpoint owns the route segment halfway to its neighbours
(route ends bound the extremes), so severe/high/no-travel miles sum
exactly to route distance. Ranking: fewest no-travel miles, fewest
severe miles, fewest high miles, lowest average risk, shortest duration.
"""

from core.risk import RISK_LEVELS, risk_rank


def summarize_checkpoints(checkpoints, distance_miles):
    """Aggregate owned segment miles by risk + miles-weighted avg risk."""
    miles = {level: 0.0 for level in RISK_LEVELS}
    weighted_rank = 0.0
    n = len(checkpoints)
    for i, cp in enumerate(checkpoints):
        prev_m = (
            checkpoints[i - 1]["miles_from_start"] if i > 0 else 0.0
        )
        next_m = (
            checkpoints[i + 1]["miles_from_start"]
            if i < n - 1
            else distance_miles
        )
        start = 0.0 if i == 0 else (prev_m + cp["miles_from_start"]) / 2
        end = (
            distance_miles
            if i == n - 1
            else (cp["miles_from_start"] + next_m) / 2
        )
        owned = max(end - start, 0.0)
        miles[cp["risk"]] += owned
        weighted_rank += risk_rank(cp["risk"]) * owned

    average_risk = (
        round(weighted_rank / distance_miles, 2)
        if distance_miles > 0
        else 0.0
    )
    return {
        "low_miles": round(miles["low"], 2),
        "moderate_miles": round(miles["moderate"], 2),
        "high_miles": round(miles["high"], 2),
        "severe_miles": round(miles["severe"], 2),
        "no_travel_miles": round(miles["no_travel"], 2),
        "average_risk": average_risk,
    }


def _sort_key(route):
    s = route["summary"]
    return (
        s["no_travel_miles"],
        s["severe_miles"],
        s["high_miles"],
        s["average_risk"],
        route["duration_minutes"],
    )


def recommendation_reason(routes, recommended):
    """Plain-English reason for the recommended route."""
    s = recommended["summary"]
    n = len(routes)
    label = recommended["id"].rsplit("-", 1)[-1]
    stats = (
        f"({s['severe_miles']} mi severe, {s['high_miles']} mi high, "
        f"{s['no_travel_miles']} mi no-travel, avg risk {s['average_risk']})"
    )

    def risk_key(route):
        r = route["summary"]
        return (
            r["no_travel_miles"],
            r["severe_miles"],
            r["high_miles"],
            r["average_risk"],
        )

    tied = sum(1 for r in routes if risk_key(r) == risk_key(recommended))
    if tied > 1:
        hours = recommended["duration_minutes"] / 60
        reason = (
            f"Route {label} is recommended: weather risk is equal across "
            f"the {n} option(s) {stats}; it is the fastest at "
            f"{hours:.1f} h."
        )
    else:
        reason = (
            f"Route {label} is recommended: it has the lowest "
            f"severe-weather exposure of the {n} option(s) {stats}."
        )
    if s["no_travel_miles"] > 0:
        reason += (
            " Note: it still crosses no-travel conditions — "
            "consider a different departure time."
        )
    return reason


def rank_routes(routes):
    """Sort route payloads best-first and pick the recommended one."""
    ordered = sorted(routes, key=_sort_key)
    recommended = ordered[0] if ordered else None
    reason = (
        recommendation_reason(ordered, recommended)
        if recommended
        else "No routes available."
    )
    return ordered, recommended, reason
