import { useEffect, useMemo, useState } from 'react'
import { ArrowDownToLine, CalendarCheck2, CalendarDays, CheckCircle2, Clock3 } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { API_MODE } from '../config.js'
import { EmptyState, ErrorState, LoadingState, PageHeading, Panel, SearchField, StatCard, StatusBadge } from '../components/UI'
import { attendanceService } from '../services/attendanceService.js'
import { downloadCsv } from '../services/exportCsv'

const demonstrationDate = '2026-12-29'
const EMPTY_RECORDS = []

function AttendancePage({ search = '' }) {
  const [query, setQuery] = useState('')
  const [date, setDate] = useState(demonstrationDate)
  const [status, setStatus] = useState('All statuses')
  const [reloadCount, setReloadCount] = useState(0)
  const requestKey = `${date}:${reloadCount}`
  const [result, setResult] = useState({ key: '', records: [], trend: [], source: API_MODE === 'demo' ? 'demo' : 'api', error: '' })

  useEffect(() => {
    let active = true
    attendanceService.getDashboardData(date)
      .then((data) => {
        if (!active) return
        setResult({ key: requestKey, records: data.records, trend: data.trend, source: data.source, error: '' })
      })
      .catch((error) => {
        if (active) setResult({ key: requestKey, records: [], trend: [], source: API_MODE === 'demo' ? 'demo' : 'api', error: error.message || 'Attendance records could not be loaded.' })
      })
    return () => { active = false }
  }, [date, reloadCount, requestKey])

  const isCurrentResult = result.key === requestKey
  const loading = !isCurrentResult
  const loadError = isCurrentResult ? result.error : ''
  const records = isCurrentResult ? result.records : EMPTY_RECORDS
  const trend = isCurrentResult ? result.trend : EMPTY_RECORDS
  const demoData = result.source === 'demo'
  const todaysRecords = useMemo(() => records.filter((record) => record.date === date), [records, date])
  const filtered = useMemo(() => todaysRecords.filter((worker) => {
    const q = `${search} ${query}`.trim().toLowerCase()
    return (!q || `${worker.name} ${worker.id} ${worker.project}`.toLowerCase().includes(q)) && (status === 'All statuses' || worker.attendance === status)
  }), [todaysRecords, search, query, status])
  const present = todaysRecords.filter((worker) => worker.attendance === 'Present').length
  const absent = todaysRecords.filter((worker) => worker.attendance === 'Absent').length
  const leave = todaysRecords.filter((worker) => worker.attendance === 'On leave').length

  return (
    <>
      <PageHeading eyebrow="WORKFORCE OPERATIONS" title="Attendance" description="Monitor daily attendance and workforce patterns across projects." actions={<button className="button button-primary" onClick={() => downloadCsv(['Worker ID', 'Worker name', 'Project', 'Date', 'Attendance status', 'Daily wage'], filtered.map((worker) => [worker.id, worker.name, worker.project, date, worker.attendance, worker.dailyWage]), `shramik-attendance-${date}.csv`)}><ArrowDownToLine size={16} /> Export CSV</button>} />
      <div className="stats-grid three-stats">
        <StatCard label="Present today" value={demoData ? '1,942' : present} change={`${present} records ${demoData ? 'in this demo view' : 'returned for this date'}`} icon={CheckCircle2} tone="olive" />
        <StatCard label="Absent today" value={demoData ? '336' : absent} change={`${absent} records ${demoData ? 'in this demo view' : 'returned for this date'}`} icon={CalendarCheck2} tone="terra" />
        <StatCard label="On approved leave" value={demoData ? '208' : leave} change={`${leave} records ${demoData ? 'in this demo view' : 'returned for this date'}`} icon={Clock3} tone="sand" />
      </div>
      {loadError && <ErrorState message={loadError} onRetry={() => setReloadCount((count) => count + 1)} />}
      <Panel title="30-day attendance trend" subtitle={`${demoData ? 'Demonstration' : 'API-backed'} daily workforce attendance across the selected date range`} className="attendance-full-panel">
        <div className="attendance-chart large-chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend} margin={{ top: 8, right: 12, left: -20, bottom: 0 }}><defs><linearGradient id="attendanceArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#641E2B" stopOpacity={0.17} /><stop offset="100%" stopColor="#641E2B" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="var(--chart-grid)" vertical={false} /><XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: 'var(--muted)', fontSize: 10 }} interval={2} /><YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: 'var(--muted)', fontSize: 10 }} tickFormatter={(value) => `${value}%`} /><Tooltip contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, color: 'var(--ink)', fontSize: 14 }} formatter={(value) => [`${value}%`, 'Attendance']} /><Area type="monotone" dataKey="present" stroke="#641E2B" strokeWidth={2.5} fill="url(#attendanceArea)" activeDot={{ r: 4 }} animationDuration={950} animationEasing="ease-out" /></AreaChart></ResponsiveContainer></div>
      </Panel>
      <Panel className="table-panel" title="Daily attendance register" subtitle={`${filtered.length} worker records · ${demoData ? 'Demonstration roster' : 'Selected API date'}`}>
        <div className="table-toolbar">
          <SearchField value={query} onChange={setQuery} placeholder="Search worker or project..." />
          <div className="toolbar-filters"><label className="date-filter"><CalendarDays size={15} /><input type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label><select className="select" value={status} onChange={(event) => setStatus(event.target.value)}><option>All statuses</option><option>Present</option><option>Absent</option><option>On leave</option></select></div>
        </div>
        <div className="table-scroll"><table className="data-table"><thead><tr><th>Worker</th><th>Project</th><th>Recorded date</th><th>Check-in</th><th>Check-out</th><th>Status</th></tr></thead><tbody>
          {loading && <tr><td colSpan="6"><LoadingState label="Loading attendance records…" /></td></tr>}
          {!loading && filtered.map((worker) => <tr key={`${worker.id}-${worker.date}`}><td><span className="table-person"><span className="person-avatar">{worker.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span><strong>{worker.name}</strong><small>{worker.workerId ?? worker.id}</small></span></span></td><td>{worker.project}</td><td>{new Date(`${date}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</td><td>{worker.checkInLabel ?? '—'}</td><td>{worker.checkOutLabel ?? '—'}</td><td><StatusBadge>{worker.attendance}</StatusBadge></td></tr>)}
          {!loading && !filtered.length && <tr><td colSpan="6"><EmptyState title="No attendance records found" detail="Try another date, search, or attendance status." /></td></tr>}
        </tbody></table></div>
      </Panel>
    </>
  )
}

export default AttendancePage
