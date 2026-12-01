const documentsPath = '/api/parking-knowledge/documents'

async function requestDocuments(path, { accessToken, signal, method = 'GET', body }) {
  const response = await fetch(path, {
    method,
    headers: {
      Authorization: `Bearer ${accessToken}`,
      ...(body && { 'Content-Type': 'application/json' }),
    },
    body: body && JSON.stringify(body),
    signal,
  })

  if (!response.ok) {
    const error = await response.json().catch(() => null)
    const detail = error?.detail
    const message = Array.isArray(detail)
      ? detail.map((issue) => issue.msg).join(' ')
      : detail
    throw new Error(message || `Request failed with status ${response.status}.`)
  }

  return response.json()
}

export function listParkingDocuments({ limit, offset, ...options }) {
  const query = new URLSearchParams({ limit, offset })
  return requestDocuments(`${documentsPath}?${query}`, options)
}

export function updateParkingDocument(id, body, options) {
  return requestDocuments(`${documentsPath}/${encodeURIComponent(id)}`, { ...options, method: 'PUT', body })
}

export function createParkingDocument(body, options) {
  return requestDocuments(documentsPath, { ...options, method: 'POST', body })
}
