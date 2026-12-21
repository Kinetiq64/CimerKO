/**
 * REST API odjemalec za modul gospodinjskih opravil (/api/chores/).
 */

function getCookie(name) {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`))
  return match ? decodeURIComponent(match[2]) : ''
}

async function apiRequest(url, options = {}) {
  const method = (options.method || 'GET').toUpperCase()
  const headers = {
    Accept: 'application/json',
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(options.headers || {}),
  }

  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCookie('csrftoken')
    if (csrf) {
      headers['X-CSRFToken'] = csrf
    }
  }

  const response = await fetch(url, {
    credentials: 'same-origin',
    ...options,
    method,
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  })

  if (response.status === 204) {
    return null
  }

  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401 || (response.status === 403 && !data.detail?.includes('gospodinjstvo'))) {
      throw new Error('Za dostop do urnika opravil se je treba najprej prijaviti.')
    }
    const message =
      data.detail ||
      Object.values(data).flat().join(' ') ||
      `Napaka strežnika (${response.status}).`
    throw new Error(message)
  }
  return data
}

export const choresApi = {
  getContext() {
    return apiRequest('/api/chores/context/')
  },
  listChores({ mine = false, includeInactive = false } = {}) {
    const params = new URLSearchParams()
    if (mine) params.set('mine', '1')
    if (includeInactive) params.set('include_inactive', '1')
    const qs = params.toString()
    return apiRequest(`/api/chores/${qs ? `?${qs}` : ''}`)
  },
  createChore(payload) {
    return apiRequest('/api/chores/', { method: 'POST', body: payload })
  },
  updateChore(choreId, payload) {
    return apiRequest(`/api/chores/${choreId}/`, { method: 'PATCH', body: payload })
  },
  deactivateChore(choreId) {
    return apiRequest(`/api/chores/${choreId}/`, { method: 'DELETE' })
  },
  completeAssignment(assignmentId, note = '') {
    return apiRequest(`/api/chores/assignments/${assignmentId}/complete/`, {
      method: 'POST',
      body: { note },
    })
  },
  getHistory(limit = 50) {
    return apiRequest(`/api/chores/history/?limit=${limit}`)
  },
  getReminders({ mine = false } = {}) {
    return apiRequest(`/api/chores/reminders/${mine ? '?mine=1' : ''}`)
  },
  listSwaps(status = 'pending') {
    return apiRequest(`/api/chores/swaps/?status=${status}`)
  },
  createSwapRequest(assignmentId, targetUserId, message = '') {
    return apiRequest(`/api/chores/assignments/${assignmentId}/swap/`, {
      method: 'POST',
      body: { target_user_id: targetUserId, message },
    })
  },
  respondSwapRequest(swapId, action) {
    return apiRequest(`/api/chores/swaps/${swapId}/respond/`, {
      method: 'POST',
      body: { action },
    })
  },
  devSwitchUser(username) {
    return apiRequest('/api/chores/dev/switch-user/', {
      method: 'POST',
      body: { username },
    })
  },
}

/**
 * Oblikuje ISO datum/čas v prijazen slovenski zapis (npr. "Danes, 18:00", "Včeraj", "Sobota, 27.12.").
 */
export function formatDueDateSl(isoString) {
  if (!isoString) return ''
  const due = new Date(isoString)
  const now = new Date()

  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const startOfDue = new Date(due.getFullYear(), due.getMonth(), due.getDate())
  const diffDays = Math.round((startOfDue - startOfToday) / 86400000)

  const hh = String(due.getHours()).padStart(2, '0')
  const mm = String(due.getMinutes()).padStart(2, '0')
  const timeStr = `${hh}:${mm}`

  if (diffDays === 0) return `Danes, ${timeStr}`
  if (diffDays === -1) return 'Včeraj'
  if (diffDays === 1) return `Jutri, ${timeStr}`

  const weekdays = ['Nedelja', 'Ponedeljek', 'Torek', 'Sreda', 'Četrtek', 'Petek', 'Sobota']
  if (diffDays > 1 && diffDays <= 6) {
    return `${weekdays[due.getDay()]}, ${timeStr}`
  }

  return due.toLocaleDateString('sl-SI', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })
}

export function formatShortDateSl(isoString) {
  if (!isoString) return ''
  return new Date(isoString).toLocaleDateString('sl-SI', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })
}
