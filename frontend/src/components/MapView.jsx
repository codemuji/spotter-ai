import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { RISK_COLOR, RISK_TEXT, worstRisk } from '../theme'
import { drawHeatmapCanvas } from '../heatmapCanvas'

function checkpointPopup(cp) {
  const time = new Date(cp.eta_iso).toUTCString().slice(17, 22)
  const date = new Date(cp.eta_iso).toUTCString().slice(0, 16)
  return `
    <div class="cp-popup">
      <strong>${date} ${time} UTC</strong>
      <div>${cp.miles_from_start} mi from start</div>
      <div>Wind ${cp.wind_mph} mph · Rain ${cp.rain_in_hr} in/hr · Snow ${cp.snow_in_hr} in/hr</div>
      <span class="risk-chip" style="color:${RISK_COLOR[cp.risk]}">
        <i style="background:${RISK_COLOR[cp.risk]}"></i>${RISK_TEXT[cp.risk]}
      </span>
    </div>`
}

export default function MapView({ plan, selectedId, onSelectRoute, heatmap }) {
  const hostRef = useRef(null)
  const mapRef = useRef(null)
  const routeLayerRef = useRef(null)
  const overlayRef = useRef(null)
  const fittedPlanRef = useRef(null)

  // Init map once.
  useEffect(() => {
    const map = L.map(hostRef.current).setView([39.5, -98.5], 4)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    }).addTo(map)
    routeLayerRef.current = L.layerGroup().addTo(map)
    overlayRef.current = L.layerGroup().addTo(map)
    mapRef.current = map
    return () => map.remove()
  }, [])

  // Draw routes + checkpoints whenever plan or selection changes.
  useEffect(() => {
    const map = mapRef.current
    const layer = routeLayerRef.current
    if (!map || !layer) return
    layer.clearLayers()
    if (!plan) return

    const bounds = []
    for (const route of plan.routes) {
      const selected = route.id === selectedId
      const color = RISK_COLOR[worstRisk(route.checkpoints)]
      const latlngs = route.geometry.coordinates.map(([lon, lat]) => [lat, lon])
      latlngs.forEach((ll) => bounds.push(ll))
      const line = L.polyline(latlngs, {
        color,
        weight: selected ? 4.5 : 2.5,
        opacity: selected ? 1 : 0.55,
      }).addTo(layer)
      line.on('click', () => onSelectRoute(route.id))
    }

    const selected = plan.routes.find((r) => r.id === selectedId)
    if (selected) {
      for (const cp of selected.checkpoints) {
        L.circleMarker([cp.lat, cp.lon], {
          radius: 7,
          color: '#ffffff',
          weight: 2,
          fillColor: RISK_COLOR[cp.risk],
          fillOpacity: 1,
        })
          .bindPopup(checkpointPopup(cp))
          .addTo(layer)
      }
    }

    if (fittedPlanRef.current !== plan && bounds.length) {
      fittedPlanRef.current = plan
      map.fitBounds(bounds, { padding: [40, 40] })
    }
  }, [plan, selectedId, onSelectRoute])

  // Heatmap overlay: redraw canvas only when visibility/hour/data change.
  const hmVisible = heatmap?.visible
  const hmHour = heatmap?.hour
  const hmPoints = heatmap?.points
  const hmBounds = heatmap?.bounds
  useEffect(() => {
    const layer = overlayRef.current
    if (!layer) return
    layer.clearLayers()
    if (!hmVisible || !hmPoints?.length || !hmBounds) return
    const canvas = drawHeatmapCanvas(hmPoints, hmHour)
    L.imageOverlay(canvas.toDataURL('image/png'), hmBounds, {
      opacity: 0.9,
      interactive: false,
    }).addTo(layer)
  }, [hmVisible, hmHour, hmPoints, hmBounds])

  return <div ref={hostRef} className="map-host" />
}
