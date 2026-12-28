import { useEffect } from 'react'
import { RISK_COLOR, RISK_ORDER, RISK_TEXT } from '../theme'

const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']

function hourLabel(hour) {
  const d = new Date(Date.now() + hour * 3600 * 1000)
  const date = `${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}`
  const time = `${String(d.getUTCHours()).padStart(2, '0')}:00`
  return `Hour ${hour} of 48 · ${date}, ${time} UTC`
}

export default function HeatmapBar({
  visible,
  onToggleVisible,
  hour,
  onHourChange,
  playing,
  onTogglePlay,
  stale,
}) {
  useEffect(() => {
    if (!playing) return
    const id = setInterval(() => onHourChange((h) => (h + 1) % 49), 800)
    return () => clearInterval(id)
  }, [playing, onHourChange])

  return (
    <div className="heatmap-bar">
      <button
        type="button"
        className={visible ? 'hm-toggle on' : 'hm-toggle'}
        onClick={onToggleVisible}
      >
        {visible ? 'Hide weather overlay' : 'Show weather overlay'}
        {stale && <span className="hm-stale">cached</span>}
      </button>
      <div className="hm-controls">
        <span className="hm-hour">{hourLabel(hour)}</span>
        <input
          type="range"
          min="0"
          max="48"
          value={hour}
          onChange={(e) => onHourChange(Number(e.target.value))}
          aria-label="Forecast hour"
        />
        <button
          type="button"
          className="hm-play"
          onClick={onTogglePlay}
          aria-label={playing ? 'Pause' : 'Play'}
        >
          {playing ? '❚❚' : '▶'}
        </button>
        <div className="hm-legend">
          {RISK_ORDER.map((level) => (
            <span key={level} className="legend-item">
              <i style={{ background: RISK_COLOR[level] }} />
              {RISK_TEXT[level]}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
