// Every call to the backend goes through this file.

// A slash at the end would give addresses like //users, which the backend does not know.
const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')
const TOKEN_KEY = 'study-assistant-token'

export const hasToken = () => localStorage.getItem(TOKEN_KEY) !== null
export const saveToken = (token) => localStorage.setItem(TOKEN_KEY, token)
export const clearToken = () => localStorage.removeItem(TOKEN_KEY)

// App.jsx sets this, to show the login form when a login has ended.
let handleLoginEnded = () => {}
export const onLoginEnded = (handler) => {
  handleLoginEnded = handler
}

async function request(path, { method = 'GET', json, form } = {}) {
  const headers = {}
  if (json) headers['Content-Type'] = 'application/json'
  if (hasToken()) headers.Authorization = `Bearer ${localStorage.getItem(TOKEN_KEY)}`

  let response
  try {
    const body = json ? JSON.stringify(json) : form
    response = await fetch(API_URL + path, { method, headers, body })
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.')
  }
  if (response.status === 204) return null

  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const message = body?.detail || 'Something went wrong on the server. Please try again.'
    if (response.status === 401 && hasToken()) handleLoginEnded(message)
    throw new Error(message)
  }
  return body
}

export const signUp = (email, password) =>
  request('/users', { method: 'POST', json: { email, password } })
export const logIn = (email, password) =>
  request('/users/login', { method: 'POST', json: { email, password } })
export const getUser = () => request('/users/me')

export const listDocuments = () => request('/documents')
export const listPages = (id) => request(`/documents/${id}/pages`)
export const summariseDocument = (id) => request(`/documents/${id}/summary`, { method: 'POST' })
export const deleteDocument = (id) => request(`/documents/${id}`, { method: 'DELETE' })

export function uploadDocument(kind, files) {
  const path = { pdf: '/documents', photo: '/documents/photos', audio: '/documents/audio' }[kind]
  const form = new FormData()
  files.forEach((file) => form.append(kind === 'photo' ? 'files' : 'file', file))
  return request(path, { method: 'POST', form })
}

export const askQuestion = (question, documentId) =>
  request('/questions', { method: 'POST', json: { question, document_id: documentId } })

export const createQuiz = (documentId) =>
  request('/quizzes', { method: 'POST', json: { document_id: documentId } })
export const markQuiz = (quizId, answers) =>
  request(`/quizzes/${quizId}/answers`, { method: 'POST', json: { answers } })
export const listTopics = () => request('/topics')
