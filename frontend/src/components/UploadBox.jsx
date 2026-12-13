export default function UploadBox({ onUpload, disabled, uploading }) {
  function handleChange(event) {
    const file = event.target.files[0]
    event.target.value = '' // Lets the user pick the same file again.
    if (file) onUpload(file)
  }

  return (
    <div className="upload">
      <label className={disabled ? 'button disabled' : 'button'}>
        {uploading ? 'Reading your PDF…' : 'Upload a PDF'}
        <input type="file" accept="application/pdf,.pdf" onChange={handleChange} disabled={disabled} />
      </label>
      <p className="hint">Up to 10 MB and 50 pages. Typed text only for now.</p>
      <p className="hint">
        Your notes are sent to Google Gemini. On its free tier, Google may use and review them, so do
        not upload private material.
      </p>
    </div>
  )
}
