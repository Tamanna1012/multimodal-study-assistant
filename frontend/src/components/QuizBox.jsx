import { useState } from 'react'
import { createQuiz, markQuiz } from '../api.js'
import { place } from '../labels.js'

export default function QuizBox({ document }) {
  const [quiz, setQuiz] = useState(null)
  const [choices, setChoices] = useState({}) // question id to option number
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function run(action) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (problem) {
      setError(problem.message)
    } finally {
      setBusy(false)
    }
  }

  const start = () =>
    run(async () => {
      const created = await createQuiz(document.id)
      setQuiz(created)
      setChoices({})
      setResult(null)
    })

  const submit = (event) => {
    event.preventDefault()
    run(async () => setResult(await markQuiz(quiz.id, choices)))
  }

  const questions = result?.questions ?? quiz?.questions ?? []

  return (
    <section className="quiz">
      <h3>Quiz</h3>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!quiz && <p>Answer a few questions to find the topics you should revise.</p>}
      {result && (
        <p className="score" role="status">
          You got {result.score} of {questions.length} right.
        </p>
      )}

      <form onSubmit={submit}>
        {questions.map((question, index) => (
          <fieldset key={question.id} disabled={busy || result !== null}>
            <legend>
              {index + 1}. {question.question}
            </legend>
            {question.options.map((option, number) => (
              <label key={number} className={result ? optionClass(question, number) : ''}>
                <input
                  type="radio"
                  name={`question-${question.id}`}
                  checked={choices[question.id] === number}
                  onChange={() => setChoices({ ...choices, [question.id]: number })}
                  required
                />
                {option}
                {result && number === question.correct_option && <strong> (correct)</strong>}
                {result && number === question.chosen_option && number !== question.correct_option && (
                  <strong> (your answer)</strong>
                )}
              </label>
            ))}
            {result && (
              <p className="hint">
                {question.explanation} See {place(document.kind, question.page_number)}. Topic:{' '}
                {question.topic}.
              </p>
            )}
          </fieldset>
        ))}
        {quiz && !result && (
          <button className="button" disabled={busy}>
            Check my answers
          </button>
        )}
      </form>

      {(!quiz || result) && (
        <button className="button" onClick={start} disabled={busy}>
          {busy ? 'Writing your quiz…' : result ? 'New quiz' : 'Start a quiz'}
        </button>
      )}
    </section>
  )
}

function optionClass(question, number) {
  if (number === question.correct_option) return 'right'
  return number === question.chosen_option ? 'wrong' : ''
}
