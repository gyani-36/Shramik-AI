import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowDownRight, ArrowRight, ArrowUpRight, BadgeAlert, Banknote, BriefcaseBusiness,
  CalendarCheck2, CheckCircle2, CircleAlert, ShieldAlert, Users,
} from 'lucide-react'
import {
  Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts'
import { adminService } from '../services/adminService'
import { PageHeading, Panel, ProgressBar, StatCard, StatusBadge } from '../components/UI'
import { attendanceDistribution, attendanceTrend, dashboardTotals, demoActivity, demoComplaints, demoInsights, demoProjects } from '../data/mockData'

const activityIcons = { worker: Users, complaint: BadgeAlert, wage: Banknote, project: BriefcaseBusiness }
const alertIcons = { wage: Banknote, attendance: CalendarCheck2, safety: ShieldAlert, compliance: CheckCircle2 }

function OverviewPage() {
  const [range, setRange] = useState('30')
  const [loaded, setLoaded] = useState(false)

  useEffect(() => {
    adminService.getDashboard().then(() => setLoaded(true))
  }, [])

  const trend = range === '7' ? attendanceTrend.slice(-7) : attendanceTrend
  const stats = [
    { label: 'Registered workers', value: dashboardTotals.registeredWorkers, change: '+8.2% this quarter', icon: Users, tone: 'burgundy', rising: true },
    { label: 'Present today', value: dashboardTotals.presentToday, change: '78% of active workforce', icon: CalendarCheck2, tone: 'olive', rising: true },
    { label: 'Pending complaints', value: dashboardTotals.pendingComplaints, change: '6 need priority review', icon: BadgeAlert, tone: 'terra', rising: false },
    { label: 'Active projects', value: dashboardTotals.activeProjects, change: 'Across 4 districts', icon: BriefcaseBusiness, tone: 'sand', rising: true },
  ]

  return (
    <>
      <PageHeading eyebrow="MONDAY, 29 DECEMBER 2026" title="Good morning, Ananya" description="Here’s what’s happening across your workforce today." actions={<button className="button button-outline" onClick={() => window.print()}><ArrowUpRight size={16} /> Share overview</button>} />
      <div className="stats-grid">
        {stats.map((stat) => <StatCard key={stat.label} {...stat} change={<><span className={stat.rising ? 'trend-up' : 'trend-warn'}>{stat.rising ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}{stat.change.split(' ')[0]}</span> {stat.change.split(' ').slice(1).join(' ')}</>} />)}
      </div>
      <div className="overview-chart-grid">
        <Panel title="Attendance overview" subtitle="Daily workforce attendance across active projects" className="attendance-panel" action={<select className="select compact" value={range} onChange={(event) => setRange(event.target.value)} aria-label="Attendance chart range"><option value="30">Last 30 days</option><option value="7">Last 7 days</option></select>}>
          <div className="chart-legend"><span><i className="legend-burgundy" /> Present</span><span><i className="legend-sand" /> Absent</span><span className="chart-insight">Average <strong>86.4%</strong> <ArrowUpRight size={13} /></span></div>
          <div className="attendance-chart">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trend} margin={{ top: 10, right: 7, left: -22, bottom: 0 }}>
                <defs><linearGradient id="presentFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#641E2B" stopOpacity={0.19} /><stop offset="95%" stopColor="#641E2B" stopOpacity={0.01} /></linearGradient></defs>
                <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
                <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: 'var(--muted)', fontSize: 10 }} interval={range === '7' ? 0 : 4} />
                <YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: 'var(--muted)', fontSize: 10 }} tickFormatter={(value) => `${value}%`} />
                <Tooltip contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, color: 'var(--ink)', fontSize: 12 }} formatter={(value, name) => [`${value}%`, name === 'present' ? 'Present' : 'Absent']} />
                <Area type="monotone" dataKey="present" stroke="#641E2B" strokeWidth={2.5} fill="url(#presentFill)" activeDot={{ r: 4, strokeWidth: 0 }} animationDuration={950} animationEasing="ease-out" />
                <Area type="monotone" dataKey="absent" stroke="#c5a783" strokeWidth={1.7} strokeDasharray="4 5" fill="transparent" activeDot={{ r: 3, strokeWidth: 0 }} animationDuration={850} animationEasing="ease-out" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel title="Attendance split" subtitle="Today · 2,486 registered workers" className="distribution-panel">
          <div className="distribution-chart">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart><Pie data={attendanceDistribution} dataKey="value" nameKey="name" innerRadius={62} outerRadius={83} paddingAngle={4} stroke="none" startAngle={90} endAngle={-270} animationDuration={850}>{attendanceDistribution.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie><Tooltip formatter={(value) => [`${value}%`, 'Workforce']} contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 10, fontSize: 14 }} /></PieChart>
            </ResponsiveContainer>
            <div className="donut-label"><strong>78%</strong><span>present</span></div>
          </div>
          <div className="distribution-legend">{attendanceDistribution.map((item) => <div key={item.name}><span><i style={{ background: item.color }} />{item.name}</span><strong>{item.value}%</strong></div>)}</div>
        </Panel>
      </div>

      <div className="overview-lower-grid">
        <Panel title="Recent complaints" subtitle="Latest worker-submitted concerns" className="complaints-panel" action={<Link className="text-link" to="/complaints">View all <ArrowRight size={14} /></Link>}>
          <div className="table-scroll"><table className="data-table compact-table"><thead><tr><th>Worker</th><th>Category</th><th>Priority</th><th>Status</th></tr></thead><tbody>
            {demoComplaints.slice(0, 4).map((complaint) => <tr key={complaint.id}><td><strong>{complaint.worker}</strong><small>{complaint.id}</small></td><td>{complaint.category}</td><td><StatusBadge>{complaint.priority}</StatusBadge></td><td><StatusBadge>{complaint.status}</StatusBadge></td></tr>)}
          </tbody></table></div>
        </Panel>
        <Panel title="Project progress" subtitle="Across active public works" action={<Link className="text-link" to="/projects">All projects <ArrowRight size={14} /></Link>}>
          <div className="project-progress-list">{demoProjects.slice(0, 3).map((project) => <div className="project-progress" key={project.id}><div className="project-line"><span className={`project-marker ${project.color}`} /><div className="project-name"><strong>{project.name}</strong><small>{project.location.split(',')[0]} · {project.workers} workers</small></div><b>{project.progress}%</b></div><ProgressBar value={project.progress} tone={project.color} /></div>)}</div>
        </Panel>
      </div>
      <div className="overview-lower-grid final-overview-grid">
        <Panel title="Recent activity" subtitle="Recent administration updates">
          <div className="activity-list">{demoActivity.map((item, index) => { const Icon = activityIcons[item.icon]; return <div className="activity-item" key={item.title}><span className={`activity-icon activity-${item.icon}`}><Icon size={16} /></span><div><strong>{item.title}</strong><small>{item.detail}</small></div><time>{item.time}</time>{index < demoActivity.length - 1 && <i className="activity-stem" />}</div> })}</div>
        </Panel>
        <Panel title="AI-generated alerts" subtitle="Preliminary signals for administrator review" action={<Link className="text-link" to="/insights">Explore <ArrowRight size={14} /></Link>}>
          <div className="alert-list">{demoInsights.slice(0, 3).map((alert) => { const Icon = alertIcons[alert.icon]; return <div className="alert-item" key={alert.title}><span className={`alert-icon ${alert.priority.toLowerCase()}`}><Icon size={16} /></span><div><div className="alert-title-row"><strong>{alert.title}</strong><StatusBadge>{alert.priority}</StatusBadge></div><p>{alert.detail}</p></div></div> })}</div>
          <div className="preliminary-note"><CircleAlert size={14} /> AI suggestions are preliminary and require administrator verification.</div>
        </Panel>
      </div>
      {!loaded && <span className="sr-only">Loading demonstration data</span>}
    </>
  )
}

export default OverviewPage
