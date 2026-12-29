import { useRef, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  FileCheck2,
  IndianRupee,
  Paperclip,
  ShieldCheck,
  Upload,
  X,
} from 'lucide-react'
import { WorkerIntegrationUnavailableError, workerService } from '../services/workerService'

const categories = [
  'Unpaid wages',
  'Delayed payment',
  'Wage discrepancy',
  'Workplace safety',
  'Harassment or misconduct',
  'Employer or contractor issue',
  'Attendance discrepancy',
  'Other labour-related issue',
]

const formatFileSize = (bytes) => (
  bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / (1024 * 1024)).toFixed(1)} MB`
)

export default function ComplaintForm() {
  const [files, setFiles] = useState([])
  const [category, setCategory] = useState('')
  const [description, setDescription] = useState('')
  const [incidentDate, setIncidentDate] = useState('')
  const [employer, setEmployer] = useState('')
  const [amount, setAmount] = useState('')
  const [draft, setDraft] = useState(null)
  const [submissionError, setSubmissionError] = useState('')
  const fileInputRef = useRef(null)

  const addFiles = (event) => {
    const selectedFiles = Array.from(event.target.files || [])
    setFiles((current) => [...current, ...selectedFiles])
    event.target.value = ''
  }

  const removeFile = (name) => {
    setFiles((current) => {
      const index = current.findIndex((file) => file.name === name)
      return index < 0 ? current : current.filter((_, fileIndex) => fileIndex !== index)
    })
  }

  const reviewComplaint = (event) => {
    event.preventDefault()
    setDraft({ category, description: description.trim(), incidentDate, employer: employer.trim(), amount })
    setSubmissionError('')
  }

  const confirmComplaint = async () => {
    if (!draft) return
    try {
      await workerService.submitComplaint()
    } catch (error) {
      if (error instanceof WorkerIntegrationUnavailableError) {
        setSubmissionError(`${error.message} Your complaint has not been submitted. No complaint ID was created.`)
        return
      }
      setSubmissionError('The complaint could not be submitted. Please try again later; no complaint ID was created.')
    }
  }

  return (
    <section className="panel complaint-panel" id="complaints">
      <div className="panel-heading">
        <div className="section-title">
          <div className="section-icon complaint-icon"><FileCheck2 size={18} /></div>
          <div>
            <h2>Wage complaints & grievances</h2>
            <p>Prepare a complaint draft and review it before submission.</p>
          </div>
        </div>
        <span className="integration-pill integration-offline">Submission unavailable</span>
      </div>

      <div className="complaint-integration-notice" role="status">
        Complaint APIs are not defined by the current backend. Review and confirmation will not send or save a complaint.
      </div>

      {draft ? (
        <div className="complaint-review">
          <h3>Review your complaint draft</h3>
          <dl>
            <div><dt>Category</dt><dd>{draft.category}</dd></div>
            <div><dt>Employer or worksite</dt><dd>{draft.employer || 'Not provided'}</dd></div>
            <div><dt>Incident date</dt><dd>{draft.incidentDate || 'Not provided'}</dd></div>
            <div><dt>Amount (optional)</dt><dd>{draft.amount ? `₹${draft.amount}` : 'Not provided'}</dd></div>
            <div className="review-description"><dt>Description</dt><dd>{draft.description}</dd></div>
            <div><dt>Evidence selected</dt><dd>{files.length ? `${files.length} file(s), not uploaded` : 'None'}</dd></div>
          </dl>
          {submissionError && <p className="form-error" role="alert">{submissionError}</p>}
          <div className="form-footer">
            <button type="button" className="button button-outline" onClick={() => { setDraft(null); setSubmissionError('') }}><ArrowLeft size={15} /> Edit draft</button>
            <button type="button" className="button button-primary" onClick={confirmComplaint}>Confirm submission <ArrowRight size={15} /></button>
          </div>
        </div>
      ) : (
        <form className="complaint-form" onSubmit={reviewComplaint}>
          <div className="form-grid">
            <label className="field">
              <span>Complaint category <b>*</b></span>
              <select required value={category} onChange={(event) => setCategory(event.target.value)}>
                <option value="" disabled>Select an issue</option>
                {categories.map((item) => <option key={item}>{item}</option>)}
              </select>
            </label>
            <label className="field">
              <span>Employer, contractor, or project</span>
              <input value={employer} onChange={(event) => setEmployer(event.target.value)} placeholder="Enter the worksite or employer" />
            </label>
          </div>
          <div className="form-grid form-grid-bottom">
            <label className="field">
              <span>Incident date</span>
              <input type="date" value={incidentDate} onChange={(event) => setIncidentDate(event.target.value)} />
            </label>
            <label className="field">
              <span>Amount involved (if known)</span>
              <div className="input-with-icon"><IndianRupee size={16} /><input type="number" min="0" value={amount} onChange={(event) => setAmount(event.target.value)} placeholder="0" /></div>
            </label>
          </div>
          <label className="field description-field">
            <span>What happened? <b>*</b></span>
            <textarea required value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Describe the issue in your own words..." rows="3" />
          </label>
          <div className="upload-row">
            <div className="upload-copy">
              <span className="upload-icon"><Paperclip size={17} /></span>
              <div><strong>Supporting evidence <span>(optional)</span></strong><small>PDF, JPG, or PNG · Selected files are not uploaded</small></div>
            </div>
            <input ref={fileInputRef} className="visually-hidden" type="file" accept=".pdf,.jpg,.jpeg,.png" multiple onChange={addFiles} aria-label="Choose evidence files" />
            <button type="button" className="button button-outline upload-button" onClick={() => fileInputRef.current?.click()}><Upload size={15} /> Choose files</button>
          </div>
          {files.length > 0 && (
            <ul className="file-list">
              {files.map((file, index) => (
                <li key={`${file.name}-${index}`}>
                  <FileCheck2 size={16} /><span>{file.name}<small>{formatFileSize(file.size)}</small></span>
                  <button type="button" onClick={() => removeFile(file.name)} aria-label={`Remove ${file.name}`}><X size={15} /></button>
                </li>
              ))}
            </ul>
          )}
          <div className="form-footer">
            <span><ShieldCheck size={15} /> Draft and selected files stay in this page only</span>
            <button className="button button-primary" type="submit">Review draft <ArrowRight size={16} /></button>
          </div>
        </form>
      )}
    </section>
  )
}
