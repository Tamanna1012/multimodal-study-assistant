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

export const listPages = (id) => request(`/documents/${id}/pages`)

export function uploadDocument(kind, files) {
  const path = { pdf: '/documents', photo: '/documents/photos', audio: '/documents/audio' }[kind]
  const form = new FormData()
  files.forEach((file) => form.append(kind === 'photo' ? 'files' : 'file', file))
  return request(path, { method: 'POST', body: form })
}

export const summariseDocument = (id) => request(`/documents/${id}/summary`, { method: 'POST' })

export const deleteDocument = (id) => request(`/documents/${id}`, { method: 'DELETE' })

export const askQuestion = (question, documentId) =>
  request('/questions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, document_id: documentId }),
  })
