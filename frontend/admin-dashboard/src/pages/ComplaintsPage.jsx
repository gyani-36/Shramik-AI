import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, ArrowUpRight, Check, Clock3, FileCheck2, ShieldAlert, UserRound } from 'lucide-react'
import { API_MODE } from '../config.js'
import { adminService } from '../services/adminService'
import { EmptyState, ErrorState, LoadingState, Modal, PageHeading, Panel, SearchField, StatusBadge } from '../components/UI'
import { persistenceMessage } from '../services/serviceMode.js'

const priorityOrder = { Urgent: 0, High: 1, Medium: 2, Low: 3 }
const complaintStatuses = ['Pending', 'Under Review', 'Resolved']

function ComplaintsPage({ search = '' }) {
  const [complaints, setComplaints] = useState([])
  const [reloadCount, setReloadCount] = useState(0)
  const [loadResult, setLoadResult] = useState({ key: -1, error: '' })
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('All statuses')
  const [priorityFilter, setPriorityFilter] = useState('All priorities')
  const [selected, setSelected] = useState(null)
  const [notice, setNotice] = useState('')
  const [savingComplaintId, setSavingComplaintId] = useState(null)
  const noticeTimer = useRef(null)

  useEffect(() => {
    let active = true
    adminService.getComplaints()
      .then((items) => {
        if (!active) return
        setComplaints(items)
        setLoadResult({ key: reloadCount, error: '' })
      })
      .catch((error) => {
        if (!active) return
        setComplaints([])
        setLoadResult({ key: reloadCount, error: error.message || 'Complaints could not be loaded.' })
      })
    return () => { active = false }
  }, [reloadCount])

  useEffect(() => () => window.clearTimeout(noticeTimer.current), [])
  const loading = loadResult.key !== reloadCount
  const loadError = loading ? '' : loadResult.error
  const filtered = useMemo(() => complaints
    .filter((item) => {
      const q = `${search} ${query}`.trim().toLowerCase()
      return (!q || `${item.id} ${item.worker} ${item.workerId} ${item.category} ${item.description}`.toLowerCase().includes(q))
        && (statusFilter === 'All statuses' || item.status === statusFilter)
        && (priorityFilter === 'All priorities' || item.priority === priorityFilter)
    })
    .sort((a, b) => priorityOrder[a.priority] - priorityOrder[b.priority]), [complaints, search, query, statusFilter, priorityFilter])

  function showNotice(nextNotice) {
    window.clearTimeout(noticeTimer.current)
    setNotice(nextNotice)
    if (nextNotice.type === 'success') {
      noticeTimer.current = window.setTimeout(() => setNotice(''), 3000)
    }
  }

  async function updateStatus(id, nextStatus) {
    if (!complaintStatuses.includes(nextStatus)) {
      showNotice({ type: 'error', message: `“${nextStatus}” is not a valid complaint status.` })
      return
    }

    setSavingComplaintId(id)
    try {
      const updated = await adminService.updateComplaintStatus(id, nextStatus)
      setComplaints((items) => items.map((item) => (
        item.id === updated.id ? { ...item, status: updated.status } : item
      )))
      setSelected((item) => item?.id === updated.id
        ? { ...item, status: updated.status }
        : item)
      showNotice({
        type: 'success',
        message: `${id} marked ${nextStatus.toLowerCase()}. ${persistenceMessage('Status saved')}`,
      })
    } catch (error) {
      showNotice({ type: 'error', message: error.message || 'The complaint status could not be updated.' })
    } finally {
      setSavingComplaintId(null)
    }
  }

  return (
    <>
      <PageHeading eyebrow="WORKER VOICE & SAFEGUARDING" title="Complaints & grievances" description="Review concerns submitted by workers and record follow-up actions." actions={<span className="confidential-label"><ShieldAlert size={15} /> Confidential case handling</span>} />
      {loadError && <ErrorState message={loadError} onRetry={() => setReloadCount((count) => count + 1)} />}
      {notice && <div className={`inline-notice ${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'} aria-live="polite">{notice.type === 'error' ? <AlertTriangle size={16} /> : <Check size={16} />}{notice.message}</div>}
      <div className="complaint-summary-grid">
        <div className="complaint-summary urgent"><AlertTriangle size={18} /><span><small>Urgent review</small><strong>{complaints.filter((item) => item.priority === 'Urgent' && item.status !== 'Resolved').length}</strong></span></div>
        <div className="complaint-summary pending"><Clock3 size={18} /><span><small>Pending</small><strong>{complaints.filter((item) => item.status === 'Pending').length}</strong></span></div>
        <div className="complaint-summary review"><FileCheck2 size={18} /><span><small>Under review</small><strong>{complaints.filter((item) => item.status === 'Under Review').length}</strong></span></div>
        <div className="complaint-summary resolved"><Check size={18} /><span><small>Resolved</small><strong>{complaints.filter((item) => item.status === 'Resolved').length}</strong></span></div>
      </div>
      <Panel className="table-panel complaint-register" title="Complaint register" subtitle={`${filtered.length} ${API_MODE === 'demo' ? 'demonstration' : 'API'} complaints · Prioritized for review`}>
        <div className="table-toolbar">
          <SearchField value={query} onChange={setQuery} placeholder="Search ID, worker or category..." />
          <div className="toolbar-filters"><select className="select" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option>All statuses</option><option>Pending</option><option>Under Review</option><option>Resolved</option></select><select className="select" value={priorityFilter} onChange={(event) => setPriorityFilter(event.target.value)}><option>All priorities</option><option>Urgent</option><option>High</option><option>Medium</option><option>Low</option></select></div>
        </div>
        <div className="table-scroll"><table className="data-table"><thead><tr><th>Case / worker</th><th>Category</th><th>Date submitted</th><th>Priority</th><th>Evidence</th><th>Status</th><th>Details</th></tr></thead><tbody>
          {loading && <tr><td colSpan="7"><LoadingState label="Loading complaints…" /></td></tr>}
          {!loading && filtered.map((item) => <tr key={item.id}><td><button className="table-person" onClick={() => setSelected(item)}><span className="person-avatar">{item.worker.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span><strong>{item.worker}</strong><small>{item.id} · {item.workerId}</small></span></button></td><td>{item.category}</td><td>{new Date(`${item.date}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</td><td><StatusBadge>{item.priority}</StatusBadge></td><td>{item.evidence ? <span className="evidence-yes"><FileCheck2 size={14} /> Attached</span> : <span className="muted-cell">Not attached</span>}</td><td><StatusBadge>{item.status}</StatusBadge></td><td><button className="icon-button row-detail-button" onClick={() => setSelected(item)} aria-label={`View ${item.id}`}><ArrowUpRight size={16} /></button></td></tr>)}
          {!loading && !filtered.length && <tr><td colSpan="7"><EmptyState title="No complaints match" detail="Adjust the search or filters to see more cases." /></td></tr>}
        </tbody></table></div>
      </Panel>
      <div className="complaint-guidance"><ShieldAlert size={16} /><span><strong>Handle sensitive reports with care.</strong> Restrict case details to authorized reviewers and follow established safeguarding and legal processes.</span></div>
      {selected && <Modal title="Complaint details" onClose={() => setSelected(null)} size="wide-modal">
        <div className="complaint-detail-top"><div><span className="case-id">{selected.id}</span><h3>{selected.category}</h3></div><StatusBadge>{selected.priority}</StatusBadge></div>
        <div className="complaint-worker-strip"><span className="person-avatar">{selected.worker.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span><strong>{selected.worker}</strong><small>{selected.workerId} · {selected.date}</small></span><UserRound size={17} /></div>
        <div className="detail-block"><span className="detail-label">WORKER DESCRIPTION</span><p>{selected.description}</p></div>
        <div className="ai-review-box"><div><span className="ai-spark">✦</span><strong>Preliminary AI analysis</strong></div><p>{selected.analysis}</p><small>Review the source records and worker’s account before making a decision.</small></div>
        <div className="evidence-row"><span><FileCheck2 size={16} /> Evidence submitted</span><StatusBadge>{selected.evidence ? 'Available' : 'Not available'}</StatusBadge></div>
        <label className="form-field status-edit"><span>Case status</span><select value={selected.status} disabled={savingComplaintId === selected.id} onChange={(event) => updateStatus(selected.id, event.target.value)}>{complaintStatuses.map((status) => <option key={status}>{status}</option>)}</select></label>
        <p className="modal-footnote">{API_MODE === 'demo' ? 'Demonstration case only. Status changes are saved in this browser, not to a backend.' : 'Status changes use the configured API. In fallback mode, check the workspace notice to confirm whether a local demo fallback was used.'}</p>
      </Modal>}
    </>
  )
}

export default ComplaintsPage
