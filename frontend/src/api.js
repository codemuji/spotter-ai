// Empty in dev (Vite proxies /api -> :8000); set VITE_API_BASE to the
// deployed backend origin in production (e.g. https://spotter-api.onrender.com).
const BASE = import.meta.env.VITE_API_BASE || ''

async function apiFetch(url, options) {
  const res = await fetch(`${BASE}${url}`, options)
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`)
  }
  return data
}

export function planTrip(payload) {
  return apiFetch('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function getHeatmap(bbox, loadLb) {
  const params = new URLSearchParams({ bbox, load_lb: loadLb })
  return apiFetch(`/api/heatmap?${params}`)
}
