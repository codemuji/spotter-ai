import { RISK_COLOR, RISK_TEXT, worstRisk } from '../theme'

function fmtMi(mi) {
  return `${Number(mi).toLocaleString('en-US', { maximumFractionDigits: 0 })} mi`
}

function fmtDuration(min) {
  const h = Math.floor(min / 60)
  const m = Math.round(min % 60)
  return h > 0 ? `${h} h ${m} m` : `${m} m`
}

function RiskChip({ level, miles }) {
  return (
    <span className="risk-chip" style={{ color: RISK_COLOR[level] }}>
      <i style={{ background: RISK_COLOR[level] }} />
      {RISK_TEXT[level]} {fmtMi(miles)}
    </span>
  )
}

export default function RouteList({
  routes,
  recommendedId,
  selectedId,
  onSelect,
  reason,
  warning,
}) {
  if (!routes || routes.length === 0) return null

  return (
    <div className="route-list">
      {warning && <div className="notice warning">{warning}</div>}
      {routes.map((route, i) => {
        const letter = String.fromCharCode(65 + i)
        const isRec = route.id === recommendedId
        const isSel = route.id === selectedId
        const spine = RISK_COLOR[worstRisk(route.checkpoints)]
        return (
          <button
            key={route.id}
            type="button"
            className={
              'route-row' + (isSel ? ' selected' : '') + (isRec ? ' recommended' : '')
            }
            onClick={() => onSelect(route.id)}
          >
            <span className="route-spine" style={{ background: spine }} />
            <span className="route-body">
              <span className="route-head">
                <span className="route-letter">{letter}</span>
                {isRec && <span className="badge-rec">★ Recommended</span>}
              </span>
              <span className="route-stats">
                {fmtMi(route.distance_miles)} · {fmtDuration(route.duration_minutes)}
              </span>
              <span className="route-risks">
                <RiskChip level="severe" miles={route.summary.severe_miles} />
                <RiskChip level="high" miles={route.summary.high_miles} />
                <RiskChip level="no_travel" miles={route.summary.no_travel_miles} />
              </span>
              <span className="route-avg">
                Avg risk: {RISK_TEXT[avgLevel(route.summary.average_risk)]}
              </span>
              {isRec && reason && (
                <span className="route-reason">{reason}</span>
              )}
            </span>
          </button>
        )
      })}
    </div>
  )
}

// average_risk is a 0-4 rank score; map back to nearest level label.
function avgLevel(score) {
  const levels = ['low', 'moderate', 'high', 'severe', 'no_travel']
  return levels[Math.max(0, Math.min(4, Math.round(score)))]
}
