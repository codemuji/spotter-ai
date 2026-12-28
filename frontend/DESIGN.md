# Spotter AI — UI Design (Step 4a, pre-React)

One screen. Map-first. The product is an operations console for a
dispatcher planning a truck move through weather — the design should
feel like instrumentation, not marketing.

## Color

Dark slate chrome around a light map — the risk palette is the only
color that matters and it has to read at a glance and in grayscale.

| Token | Hex | Use |
|---|---|---|
| `bg` | `#0B1220` | app background, deep navy-slate |
| `panel` | `#111A2E` | left panel, overlays |
| `edge` | `#1E293B` | 1px borders, dividers |
| `ink` | `#E2E8F0` | primary text |
| `muted` | `#94A3B8` | secondary text, labels |
| `accent` | `#38BDF8` | selected route, primary action, focus ring |
| `risk-low` | `#22C55E` | green |
| `risk-moderate` | `#EAB308` | amber |
| `risk-high` | `#F97316` | orange |
| `risk-severe` | `#EF4444` | red |
| `risk-no-travel` | `#8B5CF6` | violet — reads as "beyond red" |

Risk scale rationale: a traffic-light progression that ends in violet
instead of a second red, so severe and no-travel never confuse. Every
risk is also rendered as a text label — color is never the only signal
(doc 05 requirement).

Heatmap ramp: the same five colors interpolated across the 49 hourly
slots, drawn at ~45% alpha over the map tiles.

## Type

- **IBM Plex Sans** — all UI text. Industrial, neutral, made for
  transit/logistics products; avoids the Inter/Roboto default look.
- **IBM Plex Mono** — tabular data only: ETAs, distances, mileages,
  coordinates in popups. Functional (columns align), not decorative.

Scale: 12px captions / 13px body / 15px panel titles / 20px route-card
headline numbers. Sentence case everywhere; no tracked-out labels.

## Layout

```
┌──────────────┬─────────────────────────────────────────────┐
│ SPOTTER      │                                             │
│ ───────────  │              MAP (Leaflet, full-bleed)       │
│ ORIGIN       │   route polylines · checkpoint dots          │
│ [________]   │   heatmap canvas overlay (toggle)            │
│ DESTINATION  │                                             │
│ [________]   │                                             │
│ DEPARTS      │                                             │
│ [datetime]   │                                             │
│ LOAD (lb)    │                                             │
│ [______]     │                                             │
│ SPACING      │                                             │
│ (10)(25)(50) │                                             │
│              │                                             │
│ [ PLAN ROUTE ]                                            │
│              │                                             │
│ ROUTES       │   ┌─ heatmap transport (bottom overlay) ───┐ │
│ ┌──────────┐ │   │ ◀─── slider 0–48h ───▶  [play]        │ │
│ │A ★ REC   │ │   │ Hour 12 · Dec 30 14:00 UTC             │ │
│ │1004 mi   │ │   │ ▓▓░░ gradient legend low→no-travel    │ │
│ │17h 46m   │ │   └───────────────────────────────────────┘ │
│ │sev 0 · … │ │                                             │
│ └──────────┘ │                                             │
│ ┌──────────┐ │                                             │
│ │B         │ │                                             │
│ └──────────┘ │                                             │
└──────────────┴─────────────────────────────────────────────┘
```

- Left panel: fixed 360px, own scroll. Form on top, route list below.
- Map: fills remaining space; bottom ~64px reserved for the heatmap
  transport bar and legend (overlay, not a separate pane).
- Heatmap transport only appears after a successful plan (it needs a
  corridor bbox — we fit it to the recommended route's bounds plus
  padding, or the union of all returned routes).

Responsive: <1024px the panel becomes a bottom sheet over the map
(60% height, drag handle, collapsible to a slim bar). <640px route
cards go full-width inside the sheet.

## Components

**Plan form** — labeled inputs, native datetime-local, spacing as a
segmented control (10 / 25 / 50 mi — exactly the spec values), one
primary button "Plan route". Button disables while a plan is in flight.

**Route list rows** (not identical cards — rows with a risk spine):

```
┌──────────────────────────────────────────┐
│ ▌A  ★ Recommended                         │
│   1,004 mi · 17 h 46 m                    │
│   severe 0 mi · high 0 mi · no-travel 0 mi│
│   avg risk LOW          [selected]        │
│   "Fewest severe-weather miles of 2…"     │
└──────────────────────────────────────────┘
```

- Left 3px spine colored by the route's worst checkpoint risk.
- Letter badge A/B/C (route-1/2/3). Recommended row gets ★ +
  "Recommended" text badge; reason shown as one-line caption under it.
- Severe/high/no-travel counts each get a small colored text chip.
- Selected row: accent left border + subtle panel background shift;
  others dim on the map.

**Map**
- Polylines: stroke color = route's worst risk; selected route 4px
  full opacity, unselected 2.5px at 55%. ~200ms opacity transition on
  selection change (answers user action — allowed motion).
- Checkpoints (selected route only): 10px dots, fill = risk color,
  2px white ring, risk letter inside? No — dot + popup. Unselected
  routes' checkpoints hidden to reduce clutter.
- Popup: `ETA Dec 30, 14:53 UTC` / `Wind 24 mph · Rain 0.08 in/hr ·
  Snow 0.0 in/hr` / risk chip (colored + word).
- Heatmap: off by default behind a toggle "Weather overlay"; when on,
  canvas layer renders interpolated risk blobs from the 49-hour
  payload. Slider scrubs hours with zero network (payload prefetched).

**Heatmap transport** (bottom overlay, above legend):
`◀───●────────── 0–48 ──────────▶  [▶ play]` + hour readout
"Hour 12 of 48 · Dec 30, 14:00 UTC". Play advances 1h per 800ms and
loops. Legend: 5-stop gradient (green→violet) with text labels
LOW / MODERATE / HIGH / SEVERE / NO-TRAVEL.

## States

- **Empty (initial):** form visible, route area shows one line —
  "Plan a route to see weather-aware options." Map at CONUS extent,
  no heatmap transport.
- **Loading:** button → spinner + "Planning…"; route area shows 3
  skeleton rows (pulse). Pipeline takes ~5–15s due to throttled
  upstream calls, so the copy sets expectations. Form stays editable
  but submit disabled.
- **Error:** dismissible banner above route list — the API's `error`
  string verbatim + "Try again" button. Map keeps prior state.
- **Fewer-than-3:** amber info chip above route list:
  "Routing service returned 2 of 3 options for this pair."
- **No-travel present:** if the recommended route still has
  no-travel miles, an extra warning line in its reason (API already
  supplies this text — render verbatim).

## Motion

One orchestrated moment only: on plan success, route polylines draw
in left-to-right (~600ms staggered 120ms) once. Everything else is
direct manipulation feedback: selection transitions, slider recolor
(instant), popup open (Leaflet default). `prefers-reduced-motion`:
disable draw-in, keep state changes instant.

## Copy voice

Plain, operational, sentence case. Buttons say what happens:
"Plan route", "Try again", "Play"/"Pause". Errors come from the API
unchanged — never paraphrased, never apologized for.
