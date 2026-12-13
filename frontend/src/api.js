// Every call to the backend goes through this file.

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function request(path, options) {
  let response
  try {
    response = await fetch(API_URL + path, options)
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.')
  }
  if (response.status === 204) return null

  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const message = typeof body?.detail === 'string' ? body.detail : null
    throw new Error(message || 'Something went wrong on the server. Please try again.')
  }
  return body
}

export const listDocuments = () => request('/documents')

export function uploadDocument(file) {
  const form = new FormData()
  form.append('file', file)
  return request('/documents', { method: 'POST', body: form })
}

export const summariseDocument = (id) => request(`/documents/${id}/summary`, { method: 'POST' })

export const deleteDocument = (id) => request(`/documents/${id}`, { method: 'DELETE' })

export const askQuestion = (question, documentId) =>
  request('/questions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, document_id: documentId }),
  })
