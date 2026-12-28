import { RISK_COLOR } from './theme'

function mercY(lat) {
  const r = (lat * Math.PI) / 180
  return Math.log(Math.tan(Math.PI / 4 + r / 2))
}

function hexToRgba(hex, alpha) {
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`
}

/**
 * Render the prefetched heatmap payload to an offscreen canvas.
 * Pure function of (points, hour) — slider scrubs cost zero network.
 */
export function drawHeatmapCanvas(points, hour, width = 960) {
  const lats = points.map((p) => p.lat)
  const lons = points.map((p) => p.lon)
  const minLat = Math.min(...lats)
  const maxLat = Math.max(...lats)
  const minLon = Math.min(...lons)
  const maxLon = Math.max(...lons)
  const lonSpan = maxLon - minLon || 1e-6
  const ySpan = mercY(maxLat) - mercY(minLat) || 1e-6

  // Match Web Mercator aspect so blobs stay circular on screen.
  const height = Math.max(
    120,
    Math.min(900, Math.round(width * (ySpan / (lonSpan * Math.PI / 180) )))
  )

  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  ctx.clearRect(0, 0, width, height)

  const spacing = Math.sqrt((width * height) / points.length) * 1.15
  const radius = Math.max(spacing, 8)

  for (const p of points) {
    const level = p.hourly_risk[Math.min(hour, p.hourly_risk.length - 1)]
    const color = RISK_COLOR[level] || RISK_COLOR.low
    const x = ((p.lon - minLon) / lonSpan) * width
    const y = ((mercY(maxLat) - mercY(p.lat)) / ySpan) * height
    const g = ctx.createRadialGradient(x, y, 0, x, y, radius)
    g.addColorStop(0, hexToRgba(color, 0.5))
    g.addColorStop(0.6, hexToRgba(color, 0.22))
    g.addColorStop(1, hexToRgba(color, 0))
    ctx.fillStyle = g
    ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2)
  }
  return canvas
}
