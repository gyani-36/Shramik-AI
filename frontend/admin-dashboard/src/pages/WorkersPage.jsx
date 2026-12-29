import { useEffect, useMemo, useState } from 'react'
import { UserPlus, Users, Phone, MapPin, CalendarDays, Languages, Banknote, Check, Filter, RotateCcw } from 'lucide-react'
import { API_MODE } from '../config.js'
import { adminService } from '../services/adminService'
import { EmptyState, ErrorState, LoadingState, Modal, PageHeading, Panel, SearchField, StatusBadge, StatCard } from '../components/UI'
import { persistenceMessage } from '../services/serviceMode.js'

const rupees = (amount) => amount == null ? '—' : `₹${Number(amount).toLocaleString('en-IN')}`
const currentQuarterStart = new Date()
currentQuarterStart.setMonth(Math.floor(currentQuarterStart.getMonth() / 3) * 3, 1)
currentQuarterStart.setHours(0, 0, 0, 0)
const currentQuarterStartDate = currentQuarterStart.toISOString().slice(0, 10)

function WorkersPage({ search = '' }) {
  const [workers, setWorkers] = useState([])
  const [dataSource, setDataSource] = useState(API_MODE === 'demo' ? 'demo' : 'api')
  const [loadResult, setLoadResult] = useState({ key: -1, error: '' })
  const [reloadCount, setReloadCount] = useState(0)
  const [localSearch, setLocalSearch] = useState('')
  const [projectFilter, setProjectFilter] = useState('All projects')
  const [statusFilter, setStatusFilter] = useState('All statuses')
  const [selectedWorker, setSelectedWorker] = useState(null)
  const [adding, setAdding] = useState(false)
  const [notice, setNotice] = useState('')
  const [formError, setFormError] = useState('')
  const [savingWorker, setSavingWorker] = useState(false)
  const [form, setForm] = useState({ name: '', phone: '', project: '', dailyWage: '', language: 'Hindi' })

  useEffect(() => {
    let active = true
    adminService.getWorkers()
      .then((data) => {
        if (!active) return
        setWorkers(data.items)
        setDataSource(data.source)
        setLoadResult({ key: reloadCount, error: '' })
      })
      .catch((error) => {
        if (!active) return
        setWorkers([])
        setLoadResult({ key: reloadCount, error: error.message || 'Worker records could not be loaded.' })
      })
    return () => { active = false }
  }, [reloadCount])

  const loading = loadResult.key !== reloadCount
  const loadError = loading ? '' : loadResult.error

  const projects = [...new Set(workers.map((worker) => worker.project).filter(Boolean))]
  const filtered = useMemo(() => workers.filter((worker) => {
    const query = `${search} ${localSearch}`.trim().toLowerCase()
    const matchesText = !query || `${worker.name} ${worker.id} ${worker.phone} ${worker.project}`.toLowerCase().includes(query)
    return matchesText && (projectFilter === 'All projects' || worker.project === projectFilter) && (statusFilter === 'All statuses' || worker.attendance === statusFilter)
  }), [workers, search, localSearch, projectFilter, statusFilter])

  async function addWorker(event) {
    event.preventDefault()
    setSavingWorker(true)
    setFormError('')
    try {
      const result = await adminService.addWorker({
        ...form,
        attendance: 'Present',
        dailyWage: Number(form.dailyWage),
        pendingWage: 0,
        joined: new Date().toISOString().slice(0, 10),
      })
      const worker = result.worker
      setWorkers((items) => [worker, ...items])
      setDataSource((current) => current === result.source ? current : 'mixed')
      setAdding(false)
      setForm({ name: '', phone: '', project: '', dailyWage: '', language: 'Hindi' })
      setNotice(`${worker.name} added. ${persistenceMessage('Saved')}`)
      window.setTimeout(() => setNotice(''), 4500)
    } catch (error) {
      setFormError(error.message || 'The worker record could not be added.')
    } finally {
      setSavingWorker(false)
    }
  }

  const registeredCount = dataSource === 'demo' ? '2,486' : workers.length
  const activeCount = dataSource === 'demo'
    ? '2,312'
    : workers.filter((worker) => worker.registrationStatus === 'Active').length
  const newThisQuarter = dataSource === 'demo'
    ? '184'
    : workers.filter((worker) => worker.joined && worker.joined >= currentQuarterStartDate).length

  return (
    <>
      <PageHeading eyebrow="WORKFORCE DIRECTORY" title="Workers" description="Manage worker records across your public works projects." actions={<button className="button button-primary" onClick={() => setAdding(true)}><UserPlus size={16} /> Add worker</button>} />
      {notice && <div className="inline-notice"><Check size={16} />{notice}</div>}
      <div className="stats-grid three-stats">
        <StatCard label="Registered workers" value={registeredCount} change={dataSource === 'demo' ? 'Across 12 active projects' : dataSource === 'mixed' ? 'API records and local fallback' : 'Records returned by the worker API'} icon={Users} tone="burgundy" />
        <StatCard label="Active workers" value={activeCount} change={dataSource === 'demo' ? '93% of registered workforce' : 'Based on active status in available records'} icon={Check} tone="olive" />
        <StatCard label="New this quarter" value={newThisQuarter} change={dataSource === 'demo' ? 'Across 4 districts' : 'Based on returned joined dates'} icon={UserPlus} tone="sand" />
      </div>
      {loadError && <ErrorState message={loadError} onRetry={() => setReloadCount((count) => count + 1)} />}
      {loading ? <LoadingState label="Loading worker records…" /> : <Panel className="table-panel" title="Worker directory" subtitle={`${filtered.length} ${dataSource === 'demo' ? 'demonstration' : dataSource === 'mixed' ? 'combined' : 'API'} records shown`}>
        <div className="table-toolbar">
          <SearchField value={localSearch} onChange={setLocalSearch} placeholder="Search name, ID or phone..." />
          <div className="toolbar-filters">
            <label className="select-wrap"><Filter size={15} /><select className="select" value={projectFilter} onChange={(event) => setProjectFilter(event.target.value)}><option>All projects</option>{projects.map((project) => <option key={project}>{project}</option>)}</select></label>
            <select className="select" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option>All statuses</option><option>Present</option><option>Absent</option><option>On leave</option><option>Not recorded</option></select>
            <button className="button button-outline small-button" onClick={() => { setLocalSearch(''); setProjectFilter('All projects'); setStatusFilter('All statuses') }}><RotateCcw size={15} /> Reset</button>
          </div>
        </div>
        <div className="table-scroll"><table className="data-table"><thead><tr><th>Worker</th><th>Phone</th><th>Assigned project</th><th>Attendance</th><th>Daily wage</th><th>Pending wages</th></tr></thead><tbody>
          {filtered.map((worker) => <tr key={worker.id}><td><button className="table-person" onClick={() => setSelectedWorker(worker)}><span className="person-avatar">{worker.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span><strong>{worker.name}</strong><small>{worker.id}</small></span></button></td><td>{worker.phone}</td><td>{worker.project}</td><td><StatusBadge>{worker.attendance}</StatusBadge></td><td>{rupees(worker.dailyWage)} <small>/ day</small></td><td className={worker.pendingWage ? 'wage-due' : 'muted-cell'}>{worker.pendingWage ? rupees(worker.pendingWage) : '—'}</td></tr>)}
          {!filtered.length && <tr><td colSpan="6"><EmptyState title="No workers found" detail="Try changing your search or filters." /></td></tr>}
        </tbody></table></div>
      </Panel>}

      {selectedWorker && <Modal title="Worker profile" onClose={() => setSelectedWorker(null)}>
        <div className="worker-profile-head"><span className="person-avatar large">{selectedWorker.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><div><h3>{selectedWorker.name}</h3><span>{selectedWorker.id}</span></div><StatusBadge>{selectedWorker.attendance}</StatusBadge></div>
        <div className="profile-detail-grid"><div><Phone size={15} /><span><small>Phone number</small><strong>{selectedWorker.phone}</strong></span></div><div><MapPin size={15} /><span><small>Assigned project</small><strong>{selectedWorker.project}</strong></span></div><div><CalendarDays size={15} /><span><small>Joined on</small><strong>{selectedWorker.joined}</strong></span></div><div><Languages size={15} /><span><small>Preferred language</small><strong>{selectedWorker.language}</strong></span></div><div><Banknote size={15} /><span><small>Daily wage</small><strong>{rupees(selectedWorker.dailyWage)}</strong></span></div><div><Banknote size={15} /><span><small>Pending wages</small><strong>{rupees(selectedWorker.pendingWage)}</strong></span></div></div>
        <p className="modal-footnote">{dataSource === 'demo' ? 'Demonstration profile only. No live worker record is connected.' : 'Confirm profile details against authorized worker records before taking action.'}</p>
      </Modal>}

      {adding && <Modal title="Add a worker" onClose={() => setAdding(false)}>
        <form className="form-grid" onSubmit={addWorker}>
          <label className="form-field full"><span>Full name</span><input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="e.g. Ravi Prakash" /></label>
          <label className="form-field"><span>Phone number</span><input required type="tel" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} placeholder="+91 98765 43210" /></label>
          <label className="form-field"><span>Daily wage (₹)</span><input required type="number" min="1" value={form.dailyWage} onChange={(event) => setForm({ ...form, dailyWage: event.target.value })} placeholder="750" /></label>
          <label className="form-field full"><span>Assigned project</span>{API_MODE === 'demo'
            ? <select required value={form.project} onChange={(event) => setForm({ ...form, project: event.target.value })}><option value="">Select a project</option>{projects.map((project) => <option key={project}>{project}</option>)}</select>
            : <input required value={form.project} onChange={(event) => setForm({ ...form, project: event.target.value })} placeholder="Enter the backend project name" />}</label>
          <label className="form-field full"><span>Preferred language</span><select value={form.language} onChange={(event) => setForm({ ...form, language: event.target.value })}><option>Hindi</option><option>Marathi</option><option>Gujarati</option><option>Urdu</option><option>Odia</option><option>Telugu</option></select></label>
          {formError && <div className="inline-notice error full" role="alert">{formError}</div>}
          <div className="form-actions full"><button type="button" className="button button-outline" onClick={() => setAdding(false)} disabled={savingWorker}>Cancel</button><button type="submit" className="button button-primary" disabled={savingWorker}><UserPlus size={16} /> {savingWorker ? 'Saving…' : 'Add to roster'}</button></div>
        </form>
      </Modal>}
    </>
  )
}

export default WorkersPage
