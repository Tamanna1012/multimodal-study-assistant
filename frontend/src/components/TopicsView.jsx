import { useEffect, useState } from 'react'
import { listTopics } from '../api.js'

const STATUS = { weak: 'Weak, revise this', new: 'Needs more answers', good: 'Going well' }

export default function TopicsView({ onOpenDocument }) {
  const [topics, setTopics] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    listTopics()
      .then(setTopics)
      .catch((problem) => setError(problem.message))
  }, [])

  return (
    <section className="topics">
      <h2>Weak topics</h2>
      <p className="hint">A topic is weak when you get under 60% right, after at least 3 answers.</p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!topics && !error && <p>Loading…</p>}
      {topics?.length === 0 && <p>No results yet. Open a file and answer a quiz first.</p>}
      {topics?.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Topic</th>
              <th>Right</th>
              <th>Result</th>
              <th>File</th>
            </tr>
          </thead>
          <tbody>
            {topics.map((topic) => (
              <tr key={`${topic.document_id} ${topic.topic}`}>
                <td>{topic.topic}</td>
                <td>
                  {topic.correct} of {topic.answered} ({topic.percent}%)
                </td>
                <td>
                  <span className={`status ${topic.status}`}>{STATUS[topic.status]}</span>
                </td>
                <td>
                  <button className="link" onClick={() => onOpenDocument(topic.document_id)}>
                    {topic.filename}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
