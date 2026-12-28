# 06 Step-by-step Devin prompts - paste ONE at a time, report, wait

Step 1 backend+risk [DONE 2026-12-28]: Read docs 01-04 in this folder. Build Django backend skeleton and pure risk.py exactly per 03-RISK-RULES.md, unit tests every boundary/load. No frontend. Show test output, stop.

Step 2 plan API [DONE 2026-12-28]: Implement POST /api/plan per 02+04: Nominatim, OSRM alternatives=3 geojson full, haversine checkpoints interpolated, proportional ETA, Open-Meteo mph/inch nearest ETA hour cached, summaries segment-halfway, recommendation sort severe,high,avg,duration + reason, fewer-than-3 warning, clear errors. Test Chicago to Denver, show response summary, stop.

Step 3 heatmap API [DONE 2026-12-28]: GET /api/heatmap per 04, cap 120 grid, 49 hourly risks same risk.py load applied, cache. Show payload size/example, stop.

Step 4a UI design only: Read 05, use frontend-design skill, design screen layout/states/colours, no React code yet. Present design, stop for Rajat review.

Step 4b frontend: Code approved design React+Leaflet per 05, render API only, heatmap slider recolours prefetched data zero network, loading/empty/error. Show screenshots/local run, stop.

Step 5 ship [DONE 2026-12-28]: Deploy Vercel+Render/Railway, README architecture/assumptions/APIs/tests, verify hosted Chicago-Denver two loads recommendation reason. Give live URL+repo, stop.
