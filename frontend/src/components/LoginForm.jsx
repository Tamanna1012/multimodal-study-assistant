import { useState } from 'react'
import { logIn, signUp } from '../api.js'
import WakingNote from './WakingNote.jsx'

export default function LoginForm({ onLogin, notice }) {
  const [isNew, setIsNew] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const send = isNew ? signUp : logIn
      onLogin(await send(form.get('email'), form.get('password')))
    } catch (problem) {
      setError(problem.message)
      setBusy(false)
    }
  }

  return (
    <main className="login">
      <h1>Study Assistant</h1>
      <p>Summaries, answers and quizzes from your own notes.</p>
      {(error || notice) && (
        <p className="error" role="alert">
          {error || notice}
        </p>
      )}
      <form onSubmit={handleSubmit}>
        <label>
          Email
          <input name="email" type="email" autoComplete="email" required />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            autoComplete={isNew ? 'new-password' : 'current-password'}
            minLength={isNew ? 8 : 1}
            maxLength={128}
            required
          />
        </label>
        {isNew && (
          <p className="hint">
            Use at least 8 characters, and not a password from another site. It cannot be reset, so
            keep it safe.
          </p>
        )}
        <button className="button" disabled={busy}>
          {isNew ? 'Create account' : 'Log in'}
        </button>
        {busy && <WakingNote />}
      </form>
      <button
        className="link"
        onClick={() => {
          setIsNew(!isNew)
          setError('')
        }}
      >
        {isNew ? 'I already have an account' : 'Create a new account'}
      </button>
    </main>
  )
}
