const API_BASE = '/api'

async function fetchJSON(url, options = {}) {
  const res = await fetch(`${API_BASE}${url}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const err = new Error(`API error: ${res.status} ${res.statusText}`)
    err.status = res.status
    try { err.data = await res.json() } catch {}
    throw err
  }
  if (res.status === 204) return null
  return res.json()
}

export function getThreads(email) {
  if (!email || email.trim() === '') {
    return fetchJSON('/threads')
  }
  return fetchJSON(`/threads/${encodeURIComponent(email)}`)
}

export function getSentimentTrend(email) {
  return fetchJSON(`/analytics/sentiment-trend/${encodeURIComponent(email)}`)
}

export function getCategoryBreakdown() {
  return fetchJSON('/analytics/category-breakdown')
}

export function searchRag(query) {
  return fetchJSON(`/rag/search?q=${encodeURIComponent(query)}`)
}

export function getContact(email) {
  return fetchJSON(`/contacts/${encodeURIComponent(email)}`)
}

export function updateContact(email, data) {
  return fetchJSON(`/contacts/${encodeURIComponent(email)}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export function runAgent(emailId) {
  return fetchJSON(`/agent/run/${encodeURIComponent(emailId)}`, { method: 'POST' })
}

export function dryRunAgent(emailId) {
  return fetchJSON(`/agent/dry-run/${encodeURIComponent(emailId)}`, { method: 'POST' })
}

export function getAgentReasoning(emailId) {
  return fetchJSON(`/agent/reasoning/${encodeURIComponent(emailId)}`)
}

export function getReputation(companyName) {
  return fetchJSON(`/intelligence/reputation?company_name=${encodeURIComponent(companyName)}`)
}
