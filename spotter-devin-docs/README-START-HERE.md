# Spotter AI assessment - Devin build docs

Owner: Rajat Pradhan. Submit Mon 28 Dec 2026 evening IST.
Deliverables: GitHub repo, hosted app, 5-10 min Loom.

Read in order, build one step at a time, stop and report after each step:
1. 01-SCOPE.md - what to build, what NOT to build
2. 02-ARCHITECTURE.md - modules, APIs, data flow
3. 03-RISK-RULES.md - exact tables, boundaries, tests
4. 04-API-CONTRACT.md - endpoints, request/response shapes
5. 05-UI-UX-DESIGN-BRIEF.md - design screen BEFORE React code
6. 06-STEP-BY-STEP-DEVIN-PROMPTS.md - paste one prompt at a time
7. 07-ACCEPTANCE-CHECKLIST.md - verify before Loom/submit

Golden rules:
- Scoring logic in Django pure tested functions. React renders API only.
- Weather at checkpoint ETA hour, never departure/current.
- Units mph and inch from Open-Meteo, no conversion.
- Never fake a 3rd route. Disclose if OSRM returns fewer.
- Heatmap prefetch 49 hours once, slider recolours from memory, zero network.
- No secrets in repo/screenshots. Free no-key APIs only.
- Correctness and clarity over extra features.
