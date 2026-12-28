# 04 API contract

POST /api/plan
Request: {origin, destination, departure_iso, load_lb, spacing_miles}
Response: {routes:[{id,distance_miles,duration_minutes,geometry,checkpoints:[{lat,lon,miles_from_start,eta_iso,wind_mph,rain_in_hr,snow_in_hr,risk}],summary:{severe_miles,high_miles,no_travel_miles,average_risk}}],recommended_route_id,recommendation_reason,routes_returned,warning_if_fewer_than_3}
Errors: clear JSON error for geocode fail, routing fail, weather fail. Never crash, never fake data.

GET /api/heatmap?bbox=minLon,minLat,maxLon,maxLat&load_lb=
Response: {points:[{lat,lon,hourly_risk[49]}]} cap ~120 points, cached.
Frontend recolours any hour 0-48 from this payload only.
