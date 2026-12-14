import { useEffect, useState } from 'react'

const WAIT = 4000 // milliseconds

// The free server sleeps when nobody uses it. Explain the wait, but only if there is one.
export default function WakingNote() {
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), WAIT)
    return () => clearTimeout(timer)
  }, [])

  return (
    <p className="hint" role="status">
      {slow && 'The free server is waking up. This can take about a minute.'}
    </p>
  )
}
