import { useMemo, useState } from 'react'
import { ArrowDownToLine, CalendarCheck2, CalendarDays, CheckCircle2, Clock3 } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { attendanceTrend, demoWorkers } from '../data/mockData'
import { EmptyState, PageHeading, Panel, SearchField, StatCard, StatusBadge } from '../components/UI'
import { downloadCsv } from '../services/exportCsv'

const demonstrationDate = '2026-12-29'

function AttendancePage({ search = '' }) {
  const [query, setQuery] = useState('')
  const [date, setDate] = useState(demonstrationDate)
  const [status, setStatus] = useState('All statuses')
  const filtered = useMemo(() => demoWorkers.filter((worker) => {
    const q = `${search} ${query}`.trim().toLowerCase()
    return (!q || `${worker.name} ${worker.id} ${worker.project}`.toLowerCase().includes(q)) && (status === 'All statuses' || worker.attendance === status)
  }), [search, query, status])
  const present = demoWorkers.filter((worker) => worker.attendance === 'Present').length
  const absent = demoWorkers.filter((worker) => worker.attendance === 'Absent').length
  const leave = demoWorkers.filter((worker) => worker.attendance === 'On leave').length

  return (
    <>
      <PageHeading eyebrow="WORKFORCE OPERATIONS" title="Attendance" description="Monitor daily attendance and workforce patterns across projects." actions={<button className="button button-primary" onClick={() => downloadCsv(['Worker ID', 'Worker name', 'Project', 'Date', 'Attendance status', 'Daily wage'], filtered.map((worker) => [worker.id, worker.name, worker.project, date, worker.attendance, worker.dailyWage]), `shramik-attendance-${date}.csv`)}><ArrowDownToLine size={16} /> Export CSV</button>} />
      <div className="stats-grid three-stats">
        <StatCard label="Present today" value="1,942" change={`${present} records in this demo view`} icon={CheckCircle2} tone="olive" />
        <StatCard label="Absent today" value="336" change={`${absent} records in this demo view`} icon={CalendarCheck2} tone="terra" />
        <StatCard label="On approved leave" value="208" change={`${leave} records in this demo view`} icon={Clock3} tone="sand" />
      </div>
      <Panel title="30-day attendance trend" subtitle="Daily workforce attendance across active projects" className="attendance-full-panel">
        <div className="attendance-chart large-chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={attendanceTrend} margin={{ top: 8, right: 12, left: -20, bottom: 0 }}><defs><linearGradient id="attendanceArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#641E2B" stopOpacity={0.17} /><stop offset="100%" stopColor="#641E2B" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="var(--chart-grid)" vertical={false} /><XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: 'var(--muted)', fontSize: 10 }} interval={2} /><YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: 'var(--muted)', fontSize: 10 }} tickFormatter={(value) => `${value}%`} /><Tooltip contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, color: 'var(--ink)', fontSize: 14 }} formatter={(value) => [`${value}%`, 'Attendance']} /><Area type="monotone" dataKey="present" stroke="#641E2B" strokeWidth={2.5} fill="url(#attendanceArea)" activeDot={{ r: 4 }} animationDuration={950} animationEasing="ease-out" /></AreaChart></ResponsiveContainer></div>
      </Panel>
      <Panel className="table-panel" title="Daily attendance register" subtitle={`${filtered.length} worker records · Demonstration roster`}>
        <div className="table-toolbar">
          <SearchField value={query} onChange={setQuery} placeholder="Search worker or project..." />
          <div className="toolbar-filters"><label className="date-filter"><CalendarDays size={15} /><input type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label><select className="select" value={status} onChange={(event) => setStatus(event.target.value)}><option>All statuses</option><option>Present</option><option>Absent</option><option>On leave</option></select></div>
        </div>
        <div className="table-scroll"><table className="data-table"><thead><tr><th>Worker</th><th>Project</th><th>Recorded date</th><th>Check-in</th><th>Check-out</th><th>Status</th></tr></thead><tbody>
          {filtered.map((worker, index) => <tr key={worker.id}><td><span className="table-person"><span className="person-avatar">{worker.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span><strong>{worker.name}</strong><small>{worker.id}</small></span></span></td><td>{worker.project}</td><td>{new Date(`${date}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</td><td>{worker.attendance === 'Present' ? `${String(8 + (index % 2)).padStart(2, '0')}:${index % 3 ? '12' : '04'} AM` : '—'}</td><td>{worker.attendance === 'Present' ? `${String(5 + (index % 2)).padStart(2, '0')}:${index % 3 ? '36' : '52'} PM` : '—'}</td><td><StatusBadge>{worker.attendance}</StatusBadge></td></tr>)}
          {!filtered.length && <tr><td colSpan="6"><EmptyState title="No attendance records found" detail="Try another search or attendance status." /></td></tr>}
        </tbody></table></div>
      </Panel>
    </>
  )
}

export default AttendancePage
