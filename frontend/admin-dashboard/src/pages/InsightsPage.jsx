import { useMemo, useState } from 'react'
import { Activity, ArrowRight, Banknote, CalendarCheck2, CheckCircle2, CircleAlert, FileCheck2, ShieldAlert } from 'lucide-react'
import { demoInsights } from '../data/mockData'
import { PageHeading, Panel, StatusBadge } from '../components/UI'

const iconByType = { wage: Banknote, attendance: CalendarCheck2, safety: ShieldAlert, compliance: FileCheck2 }

function InsightsPage() {
  const [filter, setFilter] = useState('All signals')
  const [acknowledged, setAcknowledged] = useState([])
  const items = useMemo(() => demoInsights.filter((item) => filter === 'All signals' || item.priority === filter), [filter])

  function acknowledge(title) {
    setAcknowledged((current) => current.includes(title) ? current : [...current, title])
  }

  return (
    <>
      <PageHeading eyebrow="DECISION SUPPORT" title="AI insights" description="Early signals to help prioritize worker protection and compliance reviews." actions={<span className="preliminary-chip"><Activity size={15} /> Preliminary signals</span>} />
      <div className="ai-disclaimer"><CircleAlert size={17} /><div><strong>Administrator verification required</strong><p>These synthetic demonstration insights are preliminary suggestions, not findings or decisions. Verify source records and follow applicable review procedures.</p></div></div>
      <div className="insight-overview-grid">
        <div className="insight-overview-card"><span className="insight-overview-icon"><Activity size={18} /></span><small>Signals this week</small><strong>12</strong><span>Across 4 review areas</span></div>
        <div className="insight-overview-card"><span className="insight-overview-icon olive"><CheckCircle2 size={18} /></span><small>Reviewed by admins</small><strong>{acknowledged.length + 7}</strong><span>Review status is local demo state</span></div>
        <div className="insight-overview-card"><span className="insight-overview-icon terra"><ShieldAlert size={18} /></span><small>Priority signals</small><strong>3</strong><span>Require timely verification</span></div>
      </div>
      <Panel className="insights-panel" title="Signals to review" subtitle={`${items.length} preliminary signals`}>
        <div className="insight-filter-row">{['All signals', 'Urgent', 'High', 'Medium'].map((value) => <button key={value} className={`filter-chip ${filter === value ? 'active' : ''}`} onClick={() => setFilter(value)}>{value}</button>)}</div>
        <div className="insight-list">{items.map((item) => { const Icon = iconByType[item.icon]; const done = acknowledged.includes(item.title); return <article className={`insight-card ${done ? 'acknowledged' : ''}`} key={item.title}><span className={`insight-icon ${item.priority.toLowerCase()}`}><Icon size={19} /></span><div className="insight-content"><div className="insight-meta"><span>{item.type}</span><StatusBadge>{item.priority}</StatusBadge></div><h3>{item.title}</h3><p>{item.detail}</p><div className="insight-card-foot"><span>Generated for demonstration · Today</span><button className={`text-button ${done ? 'done' : ''}`} onClick={() => acknowledge(item.title)}>{done ? <><CheckCircle2 size={15} /> Marked for review</> : <>Mark for review <ArrowRight size={15} /></>}</button></div></div></article> })}</div>
      </Panel>
      <div className="insight-categories"><span><Banknote size={15} /> Wage discrepancy detection</span><span><CalendarCheck2 size={15} /> Attendance patterns</span><span><ShieldAlert size={15} /> Worker safety alerts</span><span><FileCheck2 size={15} /> Employer compliance</span></div>
    </>
  )
}

export default InsightsPage
