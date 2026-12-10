const API_BASE = import.meta.env.VITE_API_BASE ?? ''
const WS_BASE = API_BASE
  ? API_BASE.replace(/^http/, 'ws')
  : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`

export { API_BASE }
export const WS_URL_SIMULATE = `${WS_BASE}/ws/live/simulate`
export const WS_URL_CAPTURE = `${WS_BASE}/ws/live/capture`

async function getJson(path) {
  const res = await fetch(`${API_BASE}${path}`)
  if (!res.ok) {
    throw new Error(`${path} -> ${res.status}`)
  }
  return res.json()
}

export function fetchGraphOverview(limit = 300) {
  return getJson(`/api/graph/overview?limit=${limit}`)
}

export function fetchGraphForConnection(connectionIdx) {
  return getJson(`/api/graph/connection/${connectionIdx}`)
}

export function fetchConnectionDetail(connectionIdx) {
  return getJson(`/api/connections/${connectionIdx}`)
}

export function fetchBaselineComparison() {
  return getJson('/api/metrics/baseline')
}

export function fetchConfusionMatrix() {
  return getJson('/api/metrics/confusion-matrix')
}

export function fetchPruningSummary() {
  return getJson('/api/metrics/pruning')
}

export function fetchAblationSummary() {
  return getJson('/api/metrics/ablation')
}

export function fetchJudgeSummary() {
  return getJson('/api/metrics/judge')
}

export function staticUrl(name) {
  return `${API_BASE}/static/${name}`
}

async function postJson(path) {
  const res = await fetch(`${API_BASE}${path}`, { method: 'POST' })
  if (!res.ok) {
    throw new Error(`${path} -> ${res.status}`)
  }
  return res.json()
}

export function explainConnection(connectionIdx) {
  return postJson(`/api/connections/${connectionIdx}/explain`)
}

export function generateReport(connectionIdx, mode) {
  return postJson(`/api/connections/${connectionIdx}/report?mode=${mode}`)
}
