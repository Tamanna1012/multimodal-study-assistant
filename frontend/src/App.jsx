import { useEffect, useState } from 'react'
import { clearToken, getUser, hasToken, onLoginEnded, saveToken } from './api.js'
import LoginForm from './components/LoginForm.jsx'
import WakingNote from './components/WakingNote.jsx'
import Workspace from './components/Workspace.jsx'

export default function App() {
  const [email, setEmail] = useState('')
  const [checking, setChecking] = useState(hasToken())
  const [notice, setNotice] = useState('')

  function logOut(message = '') {
    clearToken()
    setEmail('')
    setNotice(message)
  }

  // A saved login is checked once, when the page opens.
  useEffect(() => {
    onLoginEnded(logOut)
    if (!hasToken()) return
    getUser()
      .then((user) => setEmail(user.email))
      .catch((problem) => setNotice(problem.message))
      .finally(() => setChecking(false))
  }, [])

  function handleLogin(session) {
    saveToken(session.token)
    setNotice('')
    setEmail(session.email)
  }

  if (checking) {
    return (
      <div className="login">
        <p>Loading…</p>
        <WakingNote />
      </div>
    )
  }
  if (!email) return <LoginForm onLogin={handleLogin} notice={notice} />
  return <Workspace email={email} onLogOut={() => logOut()} />
}
