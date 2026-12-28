# 01 Scope

Build weather-aware truck routing: React frontend + Django backend.

User inputs: origin, destination, departure date/time, load weight lb, checkpoint spacing 10/25/50 miles.
System outputs:
- Up to 3 route options, GeoJSON geometry, distance, duration
- Checkpoints every spacing miles, ETA per checkpoint
- Weather per checkpoint at ETA: wind mph, rain in/hr, snow in/hr
- Risk per checkpoint: low/moderate/high/severe/no-travel, load rules applied
- Route summary: severe miles, high miles, no-travel miles, average risk, duration
- Recommended route + plain-English reason
- Map: routes, checkpoint markers/popups, corridor heatmap 0-48h slider+play
- Loading, empty, error states

Scoring: 40% routes/weather/risk/recommendation, 40% UI/map/heatmap smoothness, 15% code quality, 5% docs/walkthrough.

Out of scope: auth, payments, saved trips, extra features, paid APIs, ML.
Assumptions to state in README: proportional ETA, segment ownership halfway, nearest forecast hour, OSRM alternatives may be <3.
