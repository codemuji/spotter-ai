import { useState } from 'react'

const SPACING_OPTIONS = [10, 25, 50]

function defaultDeparture() {
  const d = new Date(Date.now() + 24 * 3600 * 1000)
  d.setMinutes(0, 0, 0)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`
}

export default function PlanForm({ loading, onSubmit }) {
  const [origin, setOrigin] = useState('Chicago, IL')
  const [destination, setDestination] = useState('Denver, CO')
  const [departure, setDeparture] = useState(defaultDeparture)
  const [loadLb, setLoadLb] = useState('40000')
  const [spacing, setSpacing] = useState(25)

  function handleSubmit(e) {
    e.preventDefault()
    if (!origin.trim() || !destination.trim() || !departure) return
    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      // datetime-local is local time; send a real instant to the API.
      departure_iso: new Date(departure).toISOString(),
      load_lb: Number(loadLb),
      spacing_miles: spacing,
    })
  }

  return (
    <form className="plan-form" onSubmit={handleSubmit}>
      <label className="field">
        <span>Origin</span>
        <input
          type="text"
          value={origin}
          onChange={(e) => setOrigin(e.target.value)}
          placeholder="Chicago, IL"
          required
        />
      </label>
      <label className="field">
        <span>Destination</span>
        <input
          type="text"
          value={destination}
          onChange={(e) => setDestination(e.target.value)}
          placeholder="Denver, CO"
          required
        />
      </label>
      <label className="field">
        <span>Departure</span>
        <input
          type="datetime-local"
          value={departure}
          onChange={(e) => setDeparture(e.target.value)}
          required
        />
      </label>
      <label className="field">
        <span>Load (lb)</span>
        <input
          type="number"
          min="0"
          step="100"
          value={loadLb}
          onChange={(e) => setLoadLb(e.target.value)}
          required
        />
      </label>
      <div className="field">
        <span>Checkpoint spacing</span>
        <div className="segmented">
          {SPACING_OPTIONS.map((mi) => (
            <button
              key={mi}
              type="button"
              className={spacing === mi ? 'seg active' : 'seg'}
              onClick={() => setSpacing(mi)}
            >
              {mi} mi
            </button>
          ))}
        </div>
      </div>
      <button className="plan-button" type="submit" disabled={loading}>
        {loading ? (
          <>
            <span className="spinner" /> Planning…
          </>
        ) : (
          'Plan route'
        )}
      </button>
    </form>
  )
}
