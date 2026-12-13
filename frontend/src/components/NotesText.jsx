import { useState } from 'react'
import { listPages } from '../api.js'
import { place } from '../labels.js'

// Shows the text the app read, so the user can spot mistakes in it.
export default function NotesText({ document }) {
  const [pages, setPages] = useState(null)
  const [error, setError] = useState('')

  async function handleToggle(event) {
    if (!event.currentTarget.open || pages) return
    setError('')
    try {
      setPages(await listPages(document.id))
    } catch (problem) {
      setError(problem.message)
    }
  }

  return (
    <details className="notes-text" onToggle={handleToggle}>
      <summary>Show the text from this file</summary>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!pages && !error && <p className="hint">Loading…</p>}
      {pages?.map((page) => (
        <section key={page.page_number}>
          <h4>{place(document.kind, page.page_number)}</h4>
          <p>{page.text || 'No text was found here.'}</p>
        </section>
      ))}
    </details>
  )
}
