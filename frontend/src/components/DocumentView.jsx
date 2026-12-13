import Markdown from 'react-markdown'
import AskBox from './AskBox.jsx'
import { pages } from './DocumentList.jsx'

export default function DocumentView({ document, busy, onSummarise, onDelete }) {
  return (
    <article>
      <header>
        <div>
          <h2>{document.filename}</h2>
          <p className="hint">{pages(document.page_count)}</p>
        </div>
        <button className="quiet" onClick={onDelete} disabled={busy !== ''}>
          Delete
        </button>
      </header>

      {document.pages_without_text > 0 && (
        <p className="notice">
          No text was found on {pages(document.pages_without_text)}. Scanned or image pages are not
          read.
        </p>
      )}

      {document.summary ? (
        <div className="summary">
          <Markdown>{document.summary}</Markdown>
        </div>
      ) : busy === 'summary' ? (
        <p role="status">Writing your summary. This can take up to a minute.</p>
      ) : (
        <button className="button" onClick={onSummarise} disabled={busy !== ''}>
          Create summary
        </button>
      )}

      <AskBox documentId={document.id} />
    </article>
  )
}
