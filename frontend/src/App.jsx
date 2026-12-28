import { useCallback, useRef, useState } from 'react'
import PlanForm from './components/PlanForm.jsx'
import RouteList from './components/RouteList.jsx'
import MapView from './components/MapView.jsx'
import HeatmapBar from './components/HeatmapBar.jsx'
import { getHeatmap, planTrip } from './api.js'

function routeBbox(plan) {
  let minLon = Infinity, minLat = Infinity, maxLon = -Infinity, maxLat = -Infinity
  for (const route of plan.routes) {
    for (const [lon, lat] of route.geometry.coordinates) {
      if (lon < minLon) minLon = lon
      if (lon > maxLon) maxLon = lon
      if (lat < minLat) minLat = lat
      if (lat > maxLat) maxLat = lat
    }
  }
  const padLon = (maxLon - minLon) * 0.08
  const padLat = (maxLat - minLat) * 0.15
  return {
    bbox: [
      minLon - padLon,
      minLat - padLat,
      maxLon + padLon,
      maxLat + padLat,
    ],
    bounds: [
      [minLat - padLat, minLon - padLon],
      [maxLat + padLat, maxLon + padLon],
    ],
  }
}

export default function App() {
  const [status, setStatus] = useState('idle') // idle | loading | done | error
  const [error, setError] = useState('')
  const [plan, setPlan] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [heatmap, setHeatmap] = useState(null) // {points, bounds}
  const [hmVisible, setHmVisible] = useState(false)
  const [hmHour, setHmHour] = useState(0)
  const [hmPlaying, setHmPlaying] = useState(false)
  const [hmError, setHmError] = useState('')
  const [lastPayload, setLastPayload] = useState(null)
  const [sheetOpen, setSheetOpen] = useState(true)
  // Monotonic request id: stale plan/heatmap responses are discarded.
  const reqIdRef = useRef(0)

  const handlePlan = useCallback(async (payload) => {
    const reqId = ++reqIdRef.current
    setStatus('loading')
    setError('')
    setHmError('')
    setLastPayload(payload)
    // Prior plan + heatmap stay rendered while the new request runs.
    try {
      const result = await planTrip(payload)
      if (reqIdRef.current !== reqId) return
      setPlan(result)
      setSelectedId(result.recommended_route_id)
      setStatus('done')
      // Old corridor's overlay doesn't apply to the new routes.
      setHeatmap(null)
      setHmPlaying(false)

      // Prefetch the 49-hour heatmap once; slider scrubs from memory.
      try {
        const { bbox, bounds } = routeBbox(result)
        const data = await getHeatmap(
          bbox.map((v) => v.toFixed(4)).join(','),
          payload.load_lb
        )
        if (reqIdRef.current !== reqId) return
        setHeatmap({ points: data.points, bounds, stale: !!data.stale })
        setHmHour(0)
        setHmVisible(false)
      } catch (e) {
        if (reqIdRef.current !== reqId) return
        setHmError(`Weather overlay unavailable: ${e.message}`)
      }
    } catch (e) {
      if (reqIdRef.current !== reqId) return
      // Keep the previous plan on screen; surface the error alongside.
      setError(e.message)
      setStatus('error')
    }
  }, [])

  const heatmapView = heatmap
    ? { ...heatmap, visible: hmVisible, hour: hmHour }
    : null

  return (
    <div className="app">
      <aside className={`panel${sheetOpen ? '' : ' collapsed'}`}>
        <div className="panel-head">
          <div className="brand">
            SPOTTER<span>AI</span>
          </div>
          <button
            type="button"
            className="sheet-toggle"
            onClick={() => setSheetOpen((v) => !v)}
            aria-label={sheetOpen ? 'Collapse panel' : 'Expand panel'}
          >
            {sheetOpen ? '▾' : '▴'}
          </button>
        </div>
        <PlanForm loading={status === 'loading'} onSubmit={handlePlan} />
        <div className="routes-section">
          <h2>Routes</h2>
          {status === 'idle' && (
            <p className="hint">Plan a route to see weather-aware options.</p>
          )}
          {status === 'loading' && !plan && (
            <div className="skeletons">
              {[0, 1, 2].map((i) => (
                <div key={i} className="skeleton" />
              ))}
            </div>
          )}
          {status === 'error' && (
            <div className="notice error">
              <span>{error}</span>
              {lastPayload && (
                <button type="button" onClick={() => handlePlan(lastPayload)}>
                  Try again
                </button>
              )}
            </div>
          )}
          {hmError && <div className="notice warning">{hmError}</div>}
          {plan?.stale && (
            <div className="notice warning">
              {plan.stale_note || 'Showing cached data — live service unavailable.'}
            </div>
          )}
          {plan && (
            <RouteList
              routes={plan.routes}
              recommendedId={plan.recommended_route_id}
              selectedId={selectedId}
              onSelect={setSelectedId}
              reason={plan.recommendation_reason}
              warning={plan.warning_if_fewer_than_3}
            />
          )}
        </div>
      </aside>
      <main className="map-wrap">
        <MapView
          plan={plan}
          selectedId={selectedId}
          onSelectRoute={setSelectedId}
          heatmap={heatmapView}
        />
        {plan && heatmap && (
          <HeatmapBar
            visible={hmVisible}
            onToggleVisible={() => setHmVisible((v) => !v)}
            hour={hmHour}
            onHourChange={setHmHour}
            playing={hmPlaying}
            onTogglePlay={() => setHmPlaying((p) => !p)}
            stale={!!heatmap?.stale}
          />
        )}
      </main>
    </div>
  )
}
