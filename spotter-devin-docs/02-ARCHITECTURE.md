# 02 Architecture

Django modules:
- routing: Nominatim geocode + OSRM alternatives=3, geometries=geojson, overview=full. Cache route responses, 1 req/sec courtesy.
- checkpoints: cumulative haversine along geometry, interpolate exact point, ETA = departure + (checkpoint miles / route miles) * duration.
- weather: Open-Meteo hourly wind_speed_10m, rain, snowfall, wind_speed_unit=mph, precipitation_unit=inch. Nearest hour to ETA. Cache rounded lat/lon+hour.
- risk: pure function, see 03-RISK-RULES.md. Unit tested boundaries.
- recommend: severe/high/no-travel miles, checkpoint owns segment halfway to neighbours, sums to route miles. Sort: fewest severe, fewest high, lowest avg risk, shortest duration. No-travel called out in reason.
- heatmap: grid cap ~120 points over corridor bbox, 49 hourly risks each, cached.

Frontend React+Leaflet renders API only, no risk logic duplicated.
Deploy: frontend Vercel, Django Render/Railway free, warm before recording.
