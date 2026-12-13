import { count } from '../labels.js'

export default function DocumentList({ documents, view, onSelect, loading, disabled }) {
  if (loading) return <p className="hint">Loading your notes…</p>
  if (documents.length === 0) return <p className="hint">No notes yet.</p>

  const items = [
    { id: 'all', name: 'All notes' },
    { id: 'topics', name: 'Weak topics' },
    ...documents.map((document) => ({
      id: document.id,
      name: document.filename,
      detail: count(document.kind, document.page_count),
    })),
  ]

  return (
    <ul className="documents">
      {items.map((item) => (
        <li key={item.id}>
          <button
            className={item.id === view ? 'selected' : ''}
            aria-current={item.id === view}
            onClick={() => onSelect(item.id)}
            disabled={disabled}
          >
            <span className="filename">{item.name}</span>
            {item.detail && <span className="hint">{item.detail}</span>}
          </button>
        </li>
      ))}
    </ul>
  )
}
