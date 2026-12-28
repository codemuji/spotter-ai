"""Pure risk-scoring rules for Spotter AI.

Implements spotter-devin-docs/03-RISK-RULES.md exactly. This module must
stay free of Django imports so it can be unit tested in isolation and
reused by every app (plan summaries, heatmap grid).
"""

RISK_LEVELS = ("low", "moderate", "high", "severe", "no_travel")


def _worst(*levels):
    return max(levels, key=RISK_LEVELS.index)


def wind_risk(wind_mph):
    """<25 low, 25-34 moderate, 35-44 high, 45-54 severe, >=55 no-travel."""
    if wind_mph >= 55.0:
        return "no_travel"
    if wind_mph >= 45.0:
        return "severe"
    if wind_mph >= 35.0:
        return "high"
    if wind_mph >= 25.0:
        return "moderate"
    return "low"


def rain_risk(rain_in_hr):
    """<0.10 low, 0.10-0.25 moderate, 0.25-0.50 high, 0.50-1.00 severe, >1.00 no-travel."""
    if rain_in_hr > 1.00:
        return "no_travel"
    if rain_in_hr >= 0.50:
        return "severe"
    if rain_in_hr >= 0.25:
        return "high"
    if rain_in_hr >= 0.10:
        return "moderate"
    return "low"


def snow_risk(snow_in_hr):
    """<0.5 low, 0.5-1.0 moderate, 1.0-2.0 high, 2.0-3.0 severe, >3.0 no-travel."""
    if snow_in_hr > 3.0:
        return "no_travel"
    if snow_in_hr >= 2.0:
        return "severe"
    if snow_in_hr >= 1.0:
        return "high"
    if snow_in_hr >= 0.5:
        return "moderate"
    return "low"


def _load_risk(wind_mph, load_lb):
    """Load adjustments keyed on wind band; returns "low" when nothing applies."""
    if wind_mph >= 55.0:
        return "no_travel"
    if wind_mph >= 45.0 and load_lb > 30000:
        return "no_travel"
    if wind_mph >= 35.0 and load_lb > 40000:
        return "severe"
    return "low"


def assess_risk(wind_mph, rain_in_hr, snow_in_hr, load_lb):
    """Checkpoint risk = worst of wind/rain/snow, then load rules applied."""
    return _worst(
        wind_risk(wind_mph),
        rain_risk(rain_in_hr),
        snow_risk(snow_in_hr),
        _load_risk(wind_mph, load_lb),
    )


def risk_rank(level):
    """Ordinal rank of a risk level, for sorting/averaging later."""
    return RISK_LEVELS.index(level)
