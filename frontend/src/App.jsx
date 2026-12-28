import { useCallback, useState } from 'react'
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

  const handlePlan = useCallback(async (payload) => {
    setStatus('loading')
    setError('')
    setHmError('')
    setLastPayload(payload)
    try {
      const result = await planTrip(payload)
      setPlan(result)
      setSelectedId(result.recommended_route_id)
      setStatus('done')

      // Prefetch the 49-hour heatmap once; slider scrubs from memory.
      try {
        const { bbox, bounds } = routeBbox(result)
        const data = await getHeatmap(
          bbox.map((v) => v.toFixed(4)).join(','),
          payload.load_lb
        )
        setHeatmap({ points: data.points, bounds })
        setHmHour(0)
        setHmVisible(false)
      } catch (e) {
        setHeatmap(null)
        setHmError(`Weather overlay unavailable: ${e.message}`)
      }
    } catch (e) {
      setPlan(null)
      setHeatmap(null)
      setError(e.message)
      setStatus('error')
    }
  }, [])

  const heatmapView = heatmap
    ? { ...heatmap, visible: hmVisible, hour: hmHour }
    : null

  return (
    <div className="app">
      <aside className="panel">
        <div className="brand">
          SPOTTER<span>AI</span>
        </div>
        <PlanForm loading={status === 'loading'} onSubmit={handlePlan} />
        <div className="routes-section">
          <h2>Routes</h2>
          {status === 'idle' && (
            <p className="hint">Plan a route to see weather-aware options.</p>
          )}
          {status === 'loading' && (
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
          {status === 'done' && plan && (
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
          plan={status === 'done' ? plan : null}
          selectedId={selectedId}
          onSelectRoute={setSelectedId}
          heatmap={heatmapView}
        />
        {status === 'done' && heatmap && (
          <HeatmapBar
            visible={hmVisible}
            onToggleVisible={() => setHmVisible((v) => !v)}
            hour={hmHour}
            onHourChange={setHmHour}
            playing={hmPlaying}
            onTogglePlay={() => setHmPlaying((p) => !p)}
          />
        )}
      </main>
    </div>
  )
}
