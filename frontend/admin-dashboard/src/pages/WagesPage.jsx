import { useEffect, useMemo, useState } from 'react'
import { ArrowDownToLine, Banknote, CircleAlert, CircleCheck, WalletCards } from 'lucide-react'
import { API_MODE } from '../config.js'
import { EmptyState, ErrorState, LoadingState, PageHeading, Panel, SearchField, StatCard, StatusBadge } from '../components/UI'
import { downloadCsv } from '../services/exportCsv'
import { wagesService } from '../services/wagesService.js'

const EMPTY_RECORDS = []
const inr = (amount) => `₹${Number(amount).toLocaleString('en-IN')}`
const compactInr = (paise) => {
  const rupees = Number(paise || 0) / 100
  return rupees >= 100000 ? `₹${(rupees / 100000).toFixed(1)}L` : inr(rupees)
}

function WagesPage({ search = '' }) {
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('All records')
  const [reloadCount, setReloadCount] = useState(0)
  const [result, setResult] = useState({ key: -1, records: [], totals: null, source: API_MODE === 'demo' ? 'demo' : 'api', error: '' })

  useEffect(() => {
    let active = true
    wagesService.getWageData()
      .then((data) => {
        if (!active) return
        setResult({ key: reloadCount, records: data.records, totals: data.totals, source: data.source, error: '' })
      })
      .catch((error) => {
        if (active) setResult({ key: reloadCount, records: [], totals: null, source: API_MODE === 'demo' ? 'demo' : 'api', error: error.message || 'Wage records could not be loaded.' })
      })
    return () => { active = false }
  }, [reloadCount])

  const isCurrentResult = result.key === reloadCount
  const loading = !isCurrentResult
  const loadError = isCurrentResult ? result.error : ''
  const records = isCurrentResult ? result.records : EMPTY_RECORDS
  const totals = isCurrentResult ? result.totals : null
  const dataSource = isCurrentResult ? result.source : API_MODE === 'demo' ? 'demo' : 'api'
  const rows = useMemo(() => records.filter((worker) => {
    const q = `${search} ${query}`.trim().toLowerCase()
    const pending = Number(worker.pendingWage) > 0 || worker.paymentStatus === 'Partially Paid' || worker.paymentStatus === 'Disputed'
    return (!q || `${worker.name} ${worker.id} ${worker.project}`.toLowerCase().includes(q)) && (status === 'All records' || (status === 'Payment pending' ? pending : !pending))
  }), [records, search, query, status])

  function exportRows() {
    const exportRecords = rows.map((worker) => [worker.id, worker.name, worker.project, worker.dailyWage, worker.pendingWage, worker.paymentStatus])
    downloadCsv(['Worker ID', 'Worker name', 'Project', 'Daily wage INR', 'Pending wages INR', 'Payment status'], exportRecords, `shramik-wage-records-${new Date().toISOString().slice(0, 10)}.csv`)
  }

  const payableLabel = totals ? compactInr(totals.payablePaise) : '₹28.4L'
  const paidLabel = totals ? compactInr(totals.paidPaise) : '₹25.8L'
  const pendingLabel = totals ? compactInr(totals.pendingPaise) : '₹2.6L'
  const pendingCount = new Set(records.filter((record) => Number(record.pendingWage) > 0).map((record) => record.workerId ?? record.id)).size

  return (
    <>
      <PageHeading eyebrow="WAGE TRANSPARENCY" title="Wage monitoring" description="Review wage disbursements, pending amounts and reported discrepancies." actions={<button className="button button-primary" onClick={exportRows}><ArrowDownToLine size={16} /> Export records</button>} />
      <div className="stats-grid three-stats">
        <StatCard label={`Wages payable · ${totals ? 'API records' : 'December'}`} value={payableLabel} change={totals ? `${records.length} wage records returned` : 'Across 2,312 active workers'} icon={WalletCards} tone="burgundy" />
        <StatCard label="Wages disbursed" value={paidLabel} change={totals ? 'Sum of returned paid amounts' : '91% of scheduled payments'} icon={CircleCheck} tone="olive" />
        <StatCard label="Pending payments" value={pendingLabel} change={totals ? `${pendingCount} workers with pending amounts` : '126 worker records'} icon={CircleAlert} tone="terra" />
      </div>
      <Panel className="wage-alert-panel" title="Discrepancy watch" subtitle={totals ? 'Live discrepancy analysis is not connected to the documented wage API.' : 'Reported amounts that may need administrator verification'} action={totals ? <StatusBadge>Not connected</StatusBadge> : <StatusBadge>4 need review</StatusBadge>}>
        {totals
          ? <EmptyState title="No live discrepancy alerts" detail="The backend contract does not currently define a wage-analysis endpoint. Synthetic alerts are hidden in API mode." />
          : <div className="wage-watch-row"><span className="wage-watch-icon"><CircleAlert size={18} /></span><div><strong>4 wage records differ from reported shift totals</strong><small>Jaipur Ring Road · Submitted overtime and wage statement amounts do not match in the demonstration data.</small></div><button className="button button-outline small-button" onClick={() => document.getElementById('wage-records')?.scrollIntoView({ behavior: 'smooth' })}>Review records</button></div>}
      </Panel>
      {loadError && <ErrorState message={loadError} onRetry={() => setReloadCount((count) => count + 1)} />}
      <Panel className="table-panel" title="Worker wage register" subtitle={`${rows.length} ${dataSource === 'demo' ? 'demonstration' : 'API'} records`}>
        <div className="table-toolbar"><SearchField value={query} onChange={setQuery} placeholder="Search worker or project..." /><select className="select" value={status} onChange={(event) => setStatus(event.target.value)}><option>All records</option><option>Payment pending</option><option>Paid</option></select></div>
        <div className="table-scroll" id="wage-records"><table className="data-table"><thead><tr><th>Worker</th><th>Project</th><th>Daily rate</th><th>{totals ? 'Net wage amount' : 'Est. monthly wages'}</th><th>Pending amount</th><th>Payment status</th></tr></thead><tbody>
          {loading && <tr><td colSpan="6"><LoadingState label="Loading wage records…" /></td></tr>}
          {!loading && rows.map((worker) => <tr key={worker.recordId ?? worker.id}><td><span className="table-person"><span className="person-avatar">{worker.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span><strong>{worker.name}</strong><small>{worker.workerId ?? worker.id}</small></span></span></td><td>{worker.project}</td><td>{worker.dailyWage == null ? '—' : `${inr(worker.dailyWage)} / day`}</td><td>{worker.monthlyWage == null ? '—' : inr(worker.monthlyWage)}</td><td className={worker.pendingWage ? 'wage-due' : 'muted-cell'}>{worker.pendingWage ? inr(worker.pendingWage) : '—'}</td><td><StatusBadge>{worker.paymentStatus}</StatusBadge></td></tr>)}
          {!loading && !rows.length && <tr><td colSpan="6"><EmptyState title="No wage records found" detail="Try another search or payment status." /></td></tr>}
        </tbody></table></div>
      </Panel>
      <p className="page-disclaimer"><Banknote size={14} /> {totals ? 'Amounts are derived from backend wage records; confirm payroll calculations with the authorized source.' : 'Wage totals and worker records shown here are synthetic demonstration values.'}</p>
    </>
  )
}

export default WagesPage
