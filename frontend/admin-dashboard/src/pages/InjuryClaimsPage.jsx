import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle, ArrowUpRight, BadgeCheck, BriefcaseBusiness, Check, Clock3, FileCheck2, FileText, HeartPulse,
  RefreshCw, ShieldAlert, ShieldCheck, UserRound,
} from 'lucide-react'
import {
  Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { demoInsuranceRoutes } from '../data/injuryClaimsData.js'
import { API_MODE } from '../config.js'
import { injuryClaimsService } from '../services/injuryClaimsService.js'
import { EmptyState, Modal, PageHeading, Panel, SearchField, StatCard, StatusBadge } from '../components/UI'
import { persistenceMessage } from '../services/serviceMode.js'

const views = ['Overview', 'Injury cases', 'Insurance & benefits', 'Claims']
const claimStatuses = ['Documents Needed', 'Draft', 'Submitted', 'Under Review', 'Follow-up Required', 'Approved', 'Rejected']
const chartColors = ['#641e2b', '#a96f53', '#c4a172', '#718067']
const finalClaimStatuses = new Set(['Approved', 'Rejected'])

function formatDate(value) {
  if (!value) return 'Not submitted'
  return new Date(`${value}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

function getInitials(name) {
  return name.split(' ').map((part) => part[0]).slice(0, 2).join('')
}

function formatEstimate(value) {
  if (!Number.isFinite(value)) return 'Not assessed'
  return `₹${(value / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
}

function InjuryClaimsPage({ search = '' }) {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const linkedCaseId = searchParams.get('case')
  const [cases, setCases] = useState([])
  const [claims, setClaims] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [reloadCount, setReloadCount] = useState(0)
  const [notice, setNotice] = useState(null)
  const [view, setView] = useState(() => (
    linkedCaseId ? 'Injury cases' : search.trim()
      ? search.trim().toUpperCase().startsWith('CLM-') ? 'Claims' : 'Injury cases'
      : 'Overview'
  ))
  const [query, setQuery] = useState('')
  const [severityFilter, setSeverityFilter] = useState('All severities')
  const [caseStatusFilter, setCaseStatusFilter] = useState('All case statuses')
  const [claimStatusFilter, setClaimStatusFilter] = useState('All claim statuses')
  const [selectedCaseId, setSelectedCaseId] = useState(linkedCaseId)
  const selectedCase = cases.find((item) => item.id === selectedCaseId) ?? null
  const [selectedClaim, setSelectedClaim] = useState(null)
  const [savingClaimId, setSavingClaimId] = useState('')
  const noticeTimer = useRef(null)

  useEffect(() => {
    let active = true
    injuryClaimsService.getDashboardData()
      .then((data) => {
        if (!active) return
        setCases(data.cases)
        setClaims(data.claims)
      })
      .catch((error) => {
        if (active) setLoadError(error.message || 'Injury and claim records could not be loaded.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
      window.clearTimeout(noticeTimer.current)
    }
  }, [reloadCount])

  function retryLoadData() {
    setLoading(true)
    setLoadError('')
    setReloadCount((count) => count + 1)
  }

  const queryText = `${search} ${query}`.trim().toLowerCase()
  const filteredCases = useMemo(() => cases.filter((item) => {
    const matchesText = !queryText || `${item.id} ${item.worker} ${item.workerId} ${item.employer} ${item.worksite} ${item.injuryType}`.toLowerCase().includes(queryText)
    return matchesText
      && (severityFilter === 'All severities' || item.severity === severityFilter)
      && (caseStatusFilter === 'All case statuses' || item.status === caseStatusFilter)
  }), [cases, queryText, severityFilter, caseStatusFilter])

  const filteredClaims = useMemo(() => claims.filter((item) => {
    const linkedCase = cases.find((caseItem) => caseItem.id === item.caseId)
    const matchesText = !queryText || `${item.id} ${item.caseId} ${item.routeName} ${linkedCase?.worker ?? ''} ${linkedCase?.workerId ?? ''}`.toLowerCase().includes(queryText)
    return matchesText && (claimStatusFilter === 'All claim statuses' || item.status === claimStatusFilter)
  }), [claims, cases, queryText, claimStatusFilter])

  const severityDistribution = useMemo(() => ['Critical', 'Serious', 'Moderate', 'Minor']
    .map((severity) => ({ name: severity, value: cases.filter((item) => item.severity === severity).length }))
    .filter((item) => item.value > 0), [cases])
  const injuryTrend = useMemo(() => [
    { month: 'Jul', monthIndex: 6 },
    { month: 'Aug', monthIndex: 7 },
    { month: 'Sep', monthIndex: 8 },
    { month: 'Oct', monthIndex: 9 },
    { month: 'Nov', monthIndex: 10 },
    { month: 'Dec', monthIndex: 11 },
  ].map(({ month, monthIndex }) => ({
    month,
    reports: cases.filter((item) => new Date(`${item.incidentDate}T00:00:00`).getMonth() === monthIndex).length,
  })), [cases])
  const inProgressClaims = claims.filter((item) => !finalClaimStatuses.has(item.status)).length
  const emergencyCases = cases.filter((item) => item.emergency).length
  const awaitingCases = cases.filter((item) => item.status === 'Awaiting Verification').length
  const approvedClaims = claims.filter((item) => item.status === 'Approved').length
  const rejectedClaims = claims.filter((item) => item.status === 'Rejected').length

  function showNotice(nextNotice) {
    window.clearTimeout(noticeTimer.current)
    setNotice(nextNotice)
    if (nextNotice.type === 'success') {
      noticeTimer.current = window.setTimeout(() => setNotice(null), 4200)
    }
  }

  async function updateClaimStatus(id, nextStatus) {
    if (!claimStatuses.includes(nextStatus)) {
      showNotice({ type: 'error', message: `"${nextStatus}" is not a valid claim status.` })
      return
    }
    setSavingClaimId(id)
    try {
      const updated = await injuryClaimsService.updateClaimStatus(id, nextStatus)
      setClaims((items) => items.map((item) => item.id === updated.id ? { ...item, status: updated.status } : item))
      setSelectedClaim((item) => item?.id === updated.id ? { ...item, status: updated.status } : item)
      showNotice({ type: 'success', message: `${id} marked ${nextStatus}. ${persistenceMessage('Status saved')}` })
    } catch (error) {
      showNotice({ type: 'error', message: error.message || 'The demo claim status could not be updated.' })
    } finally {
      setSavingClaimId('')
    }
  }

  function showCasesForRoute(routeId) {
    setQuery('')
    setSeverityFilter('All severities')
    setCaseStatusFilter('All case statuses')
    setView('Injury cases')
    const firstCase = cases.find((item) => item.potentialRoutes.includes(routeId))
    if (firstCase) setSelectedCaseId(firstCase.id)
  }

  function openPolicyFromCase(policyId, caseId) {
    setSelectedCaseId(null)
    navigate(`/policies?policy=${encodeURIComponent(policyId)}&case=${encodeURIComponent(caseId)}`)
  }

  if (loading) {
    return <div className="injury-loading" role="status"><span className="loading-spinner" /> Loading fictional injury and claim records…</div>
  }

  if (loadError) {
    return (
      <>
        <PageHeading eyebrow="WORKER PROTECTION" title="Injury & insurance claims" description="Review incident records, possible protection routes and claim preparation." />
        <div className="inline-notice error" role="alert"><AlertTriangle size={16} />{loadError}<button className="button secondary compact" onClick={retryLoadData}><RefreshCw size={14} /> Retry</button></div>
      </>
    )
  }

  return (
    <>
      <PageHeading
        eyebrow="WORKER PROTECTION"
        title="Injury & insurance claims"
        description="Coordinate incident follow-up and prepare evidence for a qualified benefits reviewer."
        actions={<span className="confidential-label"><ShieldAlert size={15} /> Preliminary · human verification required</span>}
      />
      {notice && <div className={`inline-notice ${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'} aria-live="polite">
        {notice.type === 'error' ? <AlertTriangle size={16} /> : <Check size={16} />}{notice.message}
      </div>}

      <div className="injury-tabs" role="group" aria-label="Injury and insurance sections">
        {views.map((item) => <button key={item} type="button" aria-pressed={view === item} className={view === item ? 'active' : ''} onClick={() => setView(item)}>{item}</button>)}
      </div>

      {view === 'Overview' && <>
        <div className="injury-stats-grid">
          <StatCard label="Total injuries reported" value={cases.length} change="Fictional demo cases" icon={HeartPulse} />
          <StatCard label="Emergency cases" value={emergencyCases} change="Prompt follow-up needed" icon={AlertTriangle} tone="terra" />
          <StatCard label="Awaiting verification" value={awaitingCases} change="Evidence review pending" icon={Clock3} tone="sand" />
          <StatCard label="Claims in progress" value={inProgressClaims} change="Not approved or rejected" icon={FileText} tone="olive" />
          <StatCard label="Claims approved" value={approvedClaims} change="Demo status · verify decision" icon={BadgeCheck} tone="olive" />
          <StatCard label="Claims rejected" value={rejectedClaims} change="Demo status · verify decision" icon={ShieldAlert} tone="terra" />
        </div>
        <div className="injury-chart-grid">
          <Panel title="Injury reports over time" subtitle={`Monthly ${API_MODE === 'demo' ? 'fictional' : 'API/fallback'} reports · last 6 months`}>
            <div className="injury-chart"><ResponsiveContainer width="100%" height="100%">
              <AreaChart data={injuryTrend} margin={{ top: 8, right: 12, left: -20, bottom: 0 }}>
                <defs><linearGradient id="injuryTrendFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#641e2b" stopOpacity={0.24} /><stop offset="95%" stopColor="#641e2b" stopOpacity={0.01} /></linearGradient></defs>
                <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
                <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: 'var(--muted)', fontSize: 9 }} />
                <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: 'var(--muted)', fontSize: 9 }} />
                <Tooltip contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, background: 'var(--surface)', color: 'var(--ink)', fontSize: 14 }} />
                <Area type="monotone" dataKey="reports" name="Reports" stroke="#641e2b" strokeWidth={2.2} fill="url(#injuryTrendFill)" animationDuration={950} animationEasing="ease-out" />
              </AreaChart>
            </ResponsiveContainer></div>
          </Panel>
          <Panel title="Severity distribution" subtitle={`Based on current ${API_MODE === 'demo' ? 'demo' : 'API/fallback'} case records`}>
            {severityDistribution.length ? <div className="injury-severity-layout">
              <div className="injury-donut"><ResponsiveContainer width="100%" height="100%">
                <PieChart><Pie data={severityDistribution} dataKey="value" nameKey="name" innerRadius="62%" outerRadius="84%" paddingAngle={3} stroke="none" animationDuration={850}>{severityDistribution.map((item, index) => <Cell key={item.name} fill={chartColors[index]} />)}</Pie><Tooltip contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, background: 'var(--surface)', color: 'var(--ink)', fontSize: 14 }} /></PieChart>
              </ResponsiveContainer><div className="injury-donut-label"><strong>{cases.length}</strong><span>cases</span></div></div>
              <div className="distribution-legend">{severityDistribution.map((item, index) => <div key={item.name}><span><i style={{ background: chartColors[index] }} />{item.name}</span><strong>{item.value}</strong></div>)}</div>
            </div> : <EmptyState title="No severity data" detail="Severity distribution will appear when demo records are available." />}
          </Panel>
        </div>
        <Panel title="Recent injury cases" subtitle="Select a record to review available evidence and possible next steps" action={<button className="text-action" onClick={() => setView('Injury cases')}>All cases <ArrowUpRight size={14} /></button>}>
          <CaseTable items={cases.slice(0, 4)} onSelect={(item) => setSelectedCaseId(item.id)} />
        </Panel>
      </>}

      {view === 'Injury cases' && <Panel className="table-panel" title="Injury record register" subtitle={`${filteredCases.length} of ${cases.length} ${API_MODE === 'demo' ? 'fictional' : 'API/fallback'} records`}>
        <div className="table-toolbar">
          <SearchField value={query} onChange={setQuery} placeholder="Search case, worker or worksite..." />
          <div className="toolbar-filters">
            <select className="select" aria-label="Filter by severity" value={severityFilter} onChange={(event) => setSeverityFilter(event.target.value)}><option>All severities</option>{['Critical', 'Serious', 'Moderate', 'Minor'].map((value) => <option key={value}>{value}</option>)}</select>
            <select className="select" aria-label="Filter by case status" value={caseStatusFilter} onChange={(event) => setCaseStatusFilter(event.target.value)}><option>All case statuses</option>{[...new Set(cases.map((item) => item.status))].map((value) => <option key={value}>{value}</option>)}</select>
          </div>
        </div>
        <CaseTable items={filteredCases} onSelect={(item) => setSelectedCaseId(item.id)} />
      </Panel>}

      {view === 'Insurance & benefits' && <BenefitsView cases={cases} onReviewRoute={showCasesForRoute} />}

      {view === 'Claims' && <Panel className="table-panel" title="Claims management" subtitle={`${filteredClaims.length} of ${claims.length} ${API_MODE === 'demo' ? 'fictional' : 'API/fallback'} claims · Status updates use the configured service mode`}>
        <div className="table-toolbar">
          <SearchField value={query} onChange={setQuery} placeholder="Search claim, case or worker..." />
          <div className="toolbar-filters"><select className="select" aria-label="Filter by claim status" value={claimStatusFilter} onChange={(event) => setClaimStatusFilter(event.target.value)}><option>All claim statuses</option>{claimStatuses.map((status) => <option key={status}>{status}</option>)}</select></div>
        </div>
        <ClaimTable items={filteredClaims} cases={cases} savingClaimId={savingClaimId} onUpdate={updateClaimStatus} onSelect={setSelectedClaim} />
      </Panel>}

      <div className="injury-demo-caution"><ShieldCheck size={16} /><span><strong>{API_MODE === 'demo' ? 'Demonstration data only.' : 'Verify source and authorization.'}</strong> {API_MODE === 'demo' ? 'Names, case histories and claim statuses are fictional and not connected to live government, employer, insurer or worker records.' : 'The configured API is not evidence that a worker is covered or eligible. Verify all records and decisions with an authorized reviewer.'} Possible routes are not a coverage or eligibility decision.</span></div>

      {selectedCase && <CaseDetails item={selectedCase} onClose={() => setSelectedCaseId(null)} onOpenPolicy={openPolicyFromCase} />}
      {selectedClaim && <ClaimDetails item={selectedClaim} cases={cases} saving={savingClaimId === selectedClaim.id} onStatusChange={updateClaimStatus} onClose={() => setSelectedClaim(null)} />}
    </>
  )
}

function CaseTable({ items, onSelect }) {
  return <div className="table-scroll"><table className="data-table injury-case-table"><thead><tr><th>Case / worker</th><th>Employer / worksite</th><th>Injury / severity</th><th>Incident date</th><th>Treatment</th><th>Case status</th><th>Details</th></tr></thead><tbody>
    {items.map((item) => <tr key={item.id}>
      <td><button className="table-person" onClick={() => onSelect(item)}><span className="person-avatar">{getInitials(item.worker)}</span><span><strong>{item.worker}</strong><small>{item.id} · {item.workerId}</small></span></button></td>
      <td><strong>{item.employer}</strong><small>{item.worksite}</small></td>
      <td><strong>{item.injuryType}</strong><small><StatusBadge>{item.severity}</StatusBadge></small></td>
      <td>{formatDate(item.incidentDate)}</td><td>{item.treatment}</td><td><StatusBadge>{item.status}</StatusBadge></td>
      <td><button className="icon-button row-detail-button" onClick={() => onSelect(item)} aria-label={`View ${item.id}`}><ArrowUpRight size={16} /></button></td>
    </tr>)}
    {!items.length && <tr><td colSpan="7"><EmptyState title="No injury cases match" detail="Try changing the search text or filters." /></td></tr>}
  </tbody></table></div>
}

function ClaimTable({ items, cases, savingClaimId, onUpdate, onSelect }) {
  return <div className="table-scroll"><table className="data-table injury-claim-table"><thead><tr><th>Claim / worker</th><th>Linked injury case</th><th>Scheme / policy route</th><th>Provisional estimate</th><th>Submitted</th><th>Claim status</th><th>Details</th></tr></thead><tbody>
    {items.map((item) => {
      const linkedCase = cases.find((caseItem) => caseItem.id === item.caseId)
      return <tr key={item.id}>
        <td><strong>{item.id}</strong><small>{linkedCase?.worker ?? 'Worker record unavailable'}</small></td>
        <td>{item.caseId}</td><td>{item.routeName}</td>
        <td><span className="muted-cell">{formatEstimate(item.estimate)}</span><small>Provisional only</small></td><td>{formatDate(item.submitted)}</td>
        <td><div className="claim-status-control"><StatusBadge>{item.status}</StatusBadge><select className="select compact" aria-label={`Update status for ${item.id}`} value={item.status} disabled={savingClaimId === item.id} onChange={(event) => onUpdate(item.id, event.target.value)}>{claimStatuses.map((status) => <option key={status}>{status}</option>)}</select></div></td>
        <td><button className="icon-button row-detail-button" onClick={() => onSelect(item)} aria-label={`View ${item.id}`}><ArrowUpRight size={16} /></button></td>
      </tr>
    })}
    {!items.length && <tr><td colSpan="7"><EmptyState title="No claims match" detail="Try changing the search text or status filter." /></td></tr>}
  </tbody></table></div>
}

function BenefitsView({ cases, onReviewRoute }) {
  return <>
    <div className="route-safety-note"><ShieldAlert size={18} /><div><strong>Potential protection routes are not confirmed coverage or eligibility.</strong><p>Verify enrollment, active policy documents, worker records and current scheme requirements with an authorised reviewer before communicating an entitlement.</p></div></div>
    <div className="benefit-route-grid">{demoInsuranceRoutes.map((route) => {
      const caseCount = cases.filter((item) => item.potentialRoutes.includes(route.id)).length
      return <Panel key={route.id} className="benefit-route-card" title={route.name} subtitle={route.kind}>
        <div className="verification-row"><span>Coverage verification</span><StatusBadge>{route.coverage}</StatusBadge></div>
        <div className="verification-row"><span>Eligibility assessment</span><StatusBadge>{route.eligible}</StatusBadge></div>
        <div className="route-review-copy"><span>Records to review</span><p>{route.check}</p></div>
        <div className="route-card-bottom"><small>{caseCount} demo cases list as a possible review route</small><button className="text-action" onClick={() => onReviewRoute(route.id)}>Review case evidence <ArrowUpRight size={14} /></button></div>
      </Panel>
    })}</div>
    <Panel title="Coverage evidence checklist" subtitle="Coverage is only marked verified after supporting records are reviewed">
      <div className="coverage-checklist"><div><FileCheck2 size={16} /><span><strong>Statutory / board records</strong><small>Worker registration, establishment applicability and contribution history where relevant</small></span><StatusBadge>Not verified</StatusBadge></div><div><FileText size={16} /><span><strong>Insurance policy evidence</strong><small>Complete schedule, endorsements, policy period and insured-worker list</small></span><StatusBadge>Not verified</StatusBadge></div><div><UserRound size={16} /><span><strong>Worker and employment records</strong><small>Identity, work assignment, wage records and worker consent for sharing</small></span><StatusBadge>Not verified</StatusBadge></div></div>
    </Panel>
  </>
}

function CaseDetails({ item, onClose, onOpenPolicy }) {
  const routes = demoInsuranceRoutes.filter((route) => item.potentialRoutes.includes(route.id))
  return <Modal title="Injury case assessment" onClose={onClose} size="wide-modal">
    <div className="injury-detail-head"><div><span className="case-id">{item.id}</span><h3>{item.injuryType}</h3><span>{item.worker} · {item.workerId}</span></div><StatusBadge>{item.severity}</StatusBadge></div>
    <div className="case-fact-grid"><div><BriefcaseBusiness size={15} /><span><small>Employer / worksite</small><strong>{item.employer} · {item.worksite}</strong></span></div><div><UserRound size={15} /><span><small>Employment</small><strong>{item.role} · {item.employmentType}</strong></span></div><div><Clock3 size={15} /><span><small>Incident / treatment</small><strong>{formatDate(item.incidentDate)} · {item.treatment}</strong></span></div><div><FileCheck2 size={15} /><span><small>Case verification</small><strong>{item.verificationStatus}</strong></span></div></div>
    <div className="detail-block"><span className="detail-label">INCIDENT SUMMARY</span><p>{item.description}</p></div>
    <div className="ai-review-box"><div><span className="ai-spark">✦</span><strong>Preliminary AI eligibility assessment</strong></div><p>{item.policyClause}</p><small>This is a demo triage aid, not legal advice, a coverage confirmation or an eligibility decision. A qualified administrator must verify source records and applicable current rules.</small></div>
    <div className="injury-detail-columns">
      <div className="injury-detail-section"><h4>Available case documents</h4><ul>{item.policyDocuments.map((document) => <li key={document}><FileCheck2 size={14} />{document}</li>)}</ul><h4>Supporting evidence noted</h4><ul>{item.supportingEvidence.map((document) => <li key={document}><Check size={14} />{document}</li>)}</ul></div>
      <div className="injury-detail-section"><h4>Potentially applicable routes</h4><ul>{routes.map((route) => <li key={route.id}><ShieldCheck size={14} /><span>{route.name}<small>Potential route only · coverage and eligibility not verified</small><button className="text-action" onClick={() => onOpenPolicy(route.id, item.id)}>Open policy reference <ArrowUpRight size={13} /></button></span></li>)}</ul><h4>Missing documents</h4><ul>{item.missingDocuments.map((document) => <li key={document}><Clock3 size={14} />{document}</li>)}</ul></div>
    </div>
    <div className="injury-detail-section"><h4>Suggested claim preparation steps</h4><ol>{item.preparationSteps.map((step) => <li key={step}>{step}</li>)}</ol></div>
    <p className="modal-footnote">Fictional case data only. Do not rely on this assessment for a real claim or worker benefit decision.</p>
  </Modal>
}

function ClaimDetails({ item, cases, saving, onStatusChange, onClose }) {
  const linkedCase = cases.find((caseItem) => caseItem.id === item.caseId)
  return <Modal title="Claim details" onClose={onClose}>
    <div className="injury-detail-head"><div><span className="case-id">{item.id}</span><h3>{item.routeName}</h3><span>Linked case {item.caseId}</span></div><StatusBadge>{item.status}</StatusBadge></div>
    <div className="claim-detail-facts"><div><small>Worker</small><strong>{linkedCase?.worker ?? 'Worker record unavailable'}</strong></div><div><small>Claim submitted</small><strong>{formatDate(item.submitted)}</strong></div><div><small>Provisional compensation estimate</small><strong>{formatEstimate(item.estimate)}</strong><span>Illustrative only; requires evidence and human review</span></div></div>
    <div className="injury-detail-section"><h4>Required documents</h4><ul>{item.documents.map((document) => <li key={document}><FileText size={14} />{document}</li>)}</ul></div>
    <div className="detail-block"><span className="detail-label">FOLLOW-UP ACTION</span><p>{item.followUp}</p></div>
    <label className="form-field status-edit"><span>Update demo claim status</span><select value={item.status} disabled={saving} onChange={(event) => onStatusChange(item.id, event.target.value)}>{claimStatuses.map((status) => <option key={status}>{status}</option>)}</select></label>
    <p className="modal-footnote">{API_MODE === 'demo' ? 'Status changes are saved in this browser only; this dashboard is not connected to a claims backend.' : 'Status changes use the configured API. In fallback mode, check the workspace notice to confirm whether a local demo fallback was used.'}</p>
  </Modal>
}

export default InjuryClaimsPage
