// Presentation mapping only — risk levels come from the API verbatim.
export const RISK_ORDER = ['low', 'moderate', 'high', 'severe', 'no_travel']

export const RISK_COLOR = {
  low: '#22C55E',
  moderate: '#EAB308',
  high: '#F97316',
  severe: '#EF4444',
  no_travel: '#8B5CF6',
}

export const RISK_TEXT = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  severe: 'Severe',
  'no_travel': 'No-travel',
}

export function riskRank(level) {
  return RISK_ORDER.indexOf(level)
}

export function worstRisk(checkpoints) {
  let worst = 'low'
  for (const cp of checkpoints || []) {
    if (riskRank(cp.risk) > riskRank(worst)) worst = cp.risk
  }
  return worst
}

export function hexToRgba(hex, alpha) {
  const n = parseInt(hex.slice(1), 16)
  const r = (n >> 16) & 255
  const g = (n >> 8) & 255
  const b = n & 255
  return `rgba(${r},${g},${b},${alpha})`
}
