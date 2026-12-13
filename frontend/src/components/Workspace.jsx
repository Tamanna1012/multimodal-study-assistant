import { useEffect, useState } from 'react'
import { deleteDocument, listDocuments, summariseDocument, uploadDocument } from '../api.js'
import AskBox from './AskBox.jsx'
import DocumentList from './DocumentList.jsx'
import DocumentView from './DocumentView.jsx'
import TopicsView from './TopicsView.jsx'
import UploadBox from './UploadBox.jsx'

export default function Workspace({ email, onLogOut }) {
  const [documents, setDocuments] = useState([])
  const [view, setView] = useState('all') // 'all', 'topics' or a document id
  const [busy, setBusy] = useState('loading') // '', 'loading', 'upload', 'summary' or 'delete'
  const [error, setError] = useState('')

  const selected = documents.find((document) => document.id === view)

  // Run one server action at a time and show any error it gives.
  async function run(name, action) {
    setBusy(name)
    setError('')
    try {
      await action()
    } catch (problem) {
      setError(problem.message)
    } finally {
      setBusy('')
    }
  }

  useEffect(() => {
    run('loading', async () => setDocuments(await listDocuments()))
  }, [])

  async function summarise(id) {
    setBusy('summary')
    const updated = await summariseDocument(id)
    setDocuments((current) => current.map((item) => (item.id === id ? updated : item)))
  }

  const handleUpload = (kind, files) =>
    run('upload', async () => {
      const added = await uploadDocument(kind, files)
      setDocuments((current) => [added, ...current])
      setView(added.id)
      await summarise(added.id)
    })

  const handleDelete = (document) => {
    if (!window.confirm(`Delete ${document.filename} and its summary?`)) return
    run('delete', async () => {
      await deleteDocument(document.id)
      setDocuments((current) => current.filter((item) => item.id !== document.id))
      setView('all')
    })
  }

  const handleSelect = (id) => {
    setView(id)
    setError('')
  }

  return (
    <div className="layout">
      <aside>
        <h1>Study Assistant</h1>
        <p className="account">
          <span>{email}</span>
          <button className="link" onClick={onLogOut}>
            Log out
          </button>
        </p>
        <UploadBox onUpload={handleUpload} disabled={busy !== ''} uploading={busy === 'upload'} />
        <DocumentList
          documents={documents}
          view={view}
          onSelect={handleSelect}
          loading={busy === 'loading'}
          disabled={busy !== ''}
        />
      </aside>

      <main>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {view === 'topics' ? (
          <TopicsView onOpenDocument={handleSelect} />
        ) : selected ? (
          <DocumentView
            key={selected.id}
            document={selected}
            busy={busy}
            onSummarise={() => run('summary', () => summarise(selected.id))}
            onDelete={() => handleDelete(selected)}
          />
        ) : documents.length > 0 ? (
          <AskBox />
        ) : (
          <div className="empty">
            <h2>Start with your notes</h2>
            <p>Add a PDF, photos of handwritten notes or a lecture recording. You get a short summary and can
              ask questions about it.</p>
          </div>
        )}
      </main>
    </div>
  )
}
