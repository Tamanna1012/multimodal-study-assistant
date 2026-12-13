import { useEffect, useState } from 'react'
import { deleteDocument, listDocuments, summariseDocument, uploadDocument } from './api.js'
import AskBox from './components/AskBox.jsx'
import DocumentList from './components/DocumentList.jsx'
import DocumentView from './components/DocumentView.jsx'
import UploadBox from './components/UploadBox.jsx'

export default function App() {
  const [documents, setDocuments] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [busy, setBusy] = useState('loading') // '', 'loading', 'upload', 'summary' or 'delete'
  const [error, setError] = useState('')

  const selected = documents.find((document) => document.id === selectedId)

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

  const handleUpload = (file) =>
    run('upload', async () => {
      const added = await uploadDocument(file)
      setDocuments((current) => [added, ...current])
      setSelectedId(added.id)
      await summarise(added.id)
    })

  const handleDelete = (document) => {
    if (!window.confirm(`Delete ${document.filename} and its summary?`)) return
    run('delete', async () => {
      await deleteDocument(document.id)
      setDocuments((current) => current.filter((item) => item.id !== document.id))
      setSelectedId(null)
    })
  }

  const handleSelect = (id) => {
    setSelectedId(id)
    setError('')
  }

  return (
    <div className="layout">
      <aside>
        <h1>Study Assistant</h1>
        <UploadBox onUpload={handleUpload} disabled={busy !== ''} uploading={busy === 'upload'} />
        <DocumentList
          documents={documents}
          selectedId={selectedId}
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
        {selected ? (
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
            <p>Upload a PDF to get a short summary, then ask questions about it.</p>
          </div>
        )}
      </main>
    </div>
  )
}
