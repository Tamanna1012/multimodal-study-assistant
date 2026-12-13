const CHOICES = [
  { kind: 'pdf', label: 'PDF notes', accept: 'application/pdf,.pdf' },
  { kind: 'photo', label: 'Photos of notes', accept: 'image/jpeg,image/png,image/webp' },
  { kind: 'audio', label: 'Lecture audio', accept: 'audio/*,.mp3,.m4a,.wav,.ogg,.aac,.flac' },
]

export default function UploadBox({ onUpload, disabled, uploading }) {
  function handleChange(event, kind) {
    const files = [...event.target.files]
    event.target.value = '' // Lets the user pick the same file again.
    if (files.length > 0) onUpload(kind, files)
  }

  return (
    <div className="upload">
      {CHOICES.map(({ kind, label, accept }) => (
        <label key={kind} className={disabled ? 'button disabled' : 'button'}>
          {label}
          <input
            type="file"
            accept={accept}
            multiple={kind === 'photo'}
            onChange={(event) => handleChange(event, kind)}
            disabled={disabled}
          />
        </label>
      ))}
      {uploading && (
        <p role="status">Reading your file. Photos and audio can take a few minutes.</p>
      )}
      <p className="hint">PDF: 10 MB, 50 pages. Photos: 5 at a time. Audio: 20 MB.</p>
      <p className="hint">
        Your notes are sent to Google Gemini. On its free tier, Google may use and review them, so do
        not upload private material. Ask before you record a lecture.
      </p>
    </div>
  )
}
