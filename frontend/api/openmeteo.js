// Server-side proxy to Open-Meteo. Render's shared egress IP gets
// rate-limited/tarpitted by the free forecast API; Vercel's IPs are
// clean, so the Django backend falls back to this route on failure.
const UPSTREAM = 'https://api.open-meteo.com/v1/forecast'

const ALLOWED_PARAMS = new Set([
  'latitude',
  'longitude',
  'hourly',
  'daily',
  'current',
  'wind_speed_unit',
  'precipitation_unit',
  'snowfall_unit',
  'timezone',
  'forecast_days',
  'past_days',
  'forecast_hours',
  'start_date',
  'end_date',
])

export default async function handler(req, res) {
  const url = new URL(UPSTREAM)
  for (const [key, value] of Object.entries(req.query || {})) {
    if (!ALLOWED_PARAMS.has(key)) continue
    const v = Array.isArray(value) ? value.join(',') : value
    url.searchParams.set(key, v)
  }
  try {
    const upstream = await fetch(url, {
      headers: { 'User-Agent': 'spotter-ai/1.0 (weather proxy)' },
    })
    const body = await upstream.text()
    res
      .status(upstream.status)
      .setHeader('content-type', 'application/json')
      .send(body)
  } catch {
    res.status(502).json({ error: 'weather upstream unavailable' })
  }
}
