import { useState } from 'react'
import { askQuestion } from '../api.js'
import { place } from '../labels.js'

// With a documentId we search one document. Without it we search all notes.
export default function AskBox({ documentId = null }) {
  const [question, setQuestion] = useState('')
  const [history, setHistory] = useState([])
  const [asking, setAsking] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setAsking(true)
    setError('')
    try {
      const answer = await askQuestion(question.trim(), documentId)
      setHistory((current) => [{ question: question.trim(), answer }, ...current])
      setQuestion('')
    } catch (problem) {
      setError(problem.message)
    } finally {
      setAsking(false)
    }
  }

  return (
    <section className="ask">
      <h3>{documentId ? 'Ask about this document' : 'Ask all your notes'}</h3>
      <form onSubmit={handleSubmit}>
        <input
          aria-label="Your question"
          placeholder="Type your question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={500}
          disabled={asking}
        />
        <button className="button" disabled={asking || !question.trim()}>
          Ask
        </button>
      </form>
      <p className="hint">Each question is answered on its own, so write it in full.</p>

      {asking && (
        <p role="status">Searching your notes. The first question takes longer for new files.</p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {history.map(({ question, answer }, index) => (
        <div className="answer" key={history.length - index}>
          <p className="question">{question}</p>
          <p className={answer.found ? 'answer-text' : 'answer-text not-found'}>{answer.text}</p>
          {answer.sources.map((source, number) => (
            <details key={number}>
              <summary>
                {place(source.kind, source.page_number)}, {source.filename}
              </summary>
              <blockquote>{source.text}</blockquote>
            </details>
          ))}
        </div>
      ))}
    </section>
  )
}
