export default function DocumentList({ documents, selectedId, onSelect, loading, disabled }) {
  if (loading) return <p className="hint">Loading your notes…</p>
  if (documents.length === 0) return <p className="hint">No notes yet.</p>

  return (
    <ul className="documents">
      <li>
        <button
          className={selectedId === null ? 'selected' : ''}
          aria-current={selectedId === null}
          onClick={() => onSelect(null)}
          disabled={disabled}
        >
          <span className="filename">All notes</span>
        </button>
      </li>
      {documents.map((document) => (
        <li key={document.id}>
          <button
            className={document.id === selectedId ? 'selected' : ''}
            aria-current={document.id === selectedId}
            onClick={() => onSelect(document.id)}
            disabled={disabled}
          >
            <span className="filename">{document.filename}</span>
            <span className="hint">{pages(document.page_count)}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}

export const pages = (count) => (count === 1 ? '1 page' : `${count} pages`)
