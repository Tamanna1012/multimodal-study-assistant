import Markdown from 'react-markdown'
import AskBox from './AskBox.jsx'
import { count } from '../labels.js'
import NotesText from './NotesText.jsx'
import QuizBox from './QuizBox.jsx'

export default function DocumentView({ document, busy, onSummarise, onDelete }) {
  return (
    <article>
      <header>
        <div>
          <h2>{document.filename}</h2>
          <p className="hint">{count(document.kind, document.page_count)}</p>
        </div>
        <button className="quiet" onClick={onDelete} disabled={busy !== ''}>
          Delete
        </button>
      </header>

      {document.pages_without_text > 0 && (
        <p className="notice">
          No text was found on {count(document.kind, document.pages_without_text)}. Scanned or unreadable ones are not
          read.
        </p>
      )}

      {document.kind !== 'pdf' && (
        <p className="notice">
          This text was read by AI and can contain mistakes. Check it before you study from it.
        </p>
      )}
      <NotesText document={document} />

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
      <QuizBox document={document} />
    </article>
  )
}
