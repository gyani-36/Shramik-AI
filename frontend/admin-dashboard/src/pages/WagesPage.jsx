import { useMemo, useState } from 'react'
import { ArrowDownToLine, Banknote, CircleAlert, CircleCheck, WalletCards } from 'lucide-react'
import { demoWorkers } from '../data/mockData'
import { EmptyState, PageHeading, Panel, SearchField, StatCard, StatusBadge } from '../components/UI'
import { downloadCsv } from '../services/exportCsv'

const inr = (amount) => `₹${Number(amount).toLocaleString('en-IN')}`

function WagesPage({ search = '' }) {
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('All records')
  const rows = useMemo(() => demoWorkers.filter((worker) => {
    const q = `${search} ${query}`.trim().toLowerCase()
    return (!q || `${worker.name} ${worker.id} ${worker.project}`.toLowerCase().includes(q)) && (status === 'All records' || (status === 'Payment pending' ? worker.pendingWage > 0 : worker.pendingWage === 0))
  }), [search, query, status])

  function exportRows() {
    const records = rows.map((worker) => [worker.id, worker.name, worker.project, worker.dailyWage, worker.pendingWage, worker.pendingWage ? 'Payment pending' : 'Paid'])
    downloadCsv(['Worker ID', 'Worker name', 'Project', 'Daily wage INR', 'Pending wages INR', 'Payment status'], records, `shramik-wage-records-${new Date().toISOString().slice(0, 10)}.csv`)
  }

  return (
    <>
      <PageHeading eyebrow="WAGE TRANSPARENCY" title="Wage monitoring" description="Review wage disbursements, pending amounts and reported discrepancies." actions={<button className="button button-primary" onClick={exportRows}><ArrowDownToLine size={16} /> Export records</button>} />
      <div className="stats-grid three-stats">
        <StatCard label="Wages payable · December" value="₹28.4L" change="Across 2,312 active workers" icon={WalletCards} tone="burgundy" />
        <StatCard label="Wages disbursed" value="₹25.8L" change="91% of scheduled payments" icon={CircleCheck} tone="olive" />
        <StatCard label="Pending payments" value="₹2.6L" change="126 worker records" icon={CircleAlert} tone="terra" />
      </div>
      <Panel className="wage-alert-panel" title="Discrepancy watch" subtitle="Reported amounts that may need administrator verification" action={<StatusBadge>4 need review</StatusBadge>}>
        <div className="wage-watch-row"><span className="wage-watch-icon"><CircleAlert size={18} /></span><div><strong>4 wage records differ from reported shift totals</strong><small>Jaipur Ring Road · Submitted overtime and wage statement amounts do not match in the demonstration data.</small></div><button className="button button-outline small-button" onClick={() => document.getElementById('wage-records')?.scrollIntoView({ behavior: 'smooth' })}>Review records</button></div>
      </Panel>
      <Panel className="table-panel" title="Worker wage register" subtitle={`${rows.length} demonstration records`}>
        <div className="table-toolbar"><SearchField value={query} onChange={setQuery} placeholder="Search worker or project..." /><select className="select" value={status} onChange={(event) => setStatus(event.target.value)}><option>All records</option><option>Payment pending</option><option>Paid</option></select></div>
        <div className="table-scroll" id="wage-records"><table className="data-table"><thead><tr><th>Worker</th><th>Project</th><th>Daily rate</th><th>Est. monthly wages</th><th>Pending amount</th><th>Payment status</th></tr></thead><tbody>
          {rows.map((worker) => <tr key={worker.id}><td><span className="table-person"><span className="person-avatar">{worker.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span><strong>{worker.name}</strong><small>{worker.id}</small></span></span></td><td>{worker.project}</td><td>{inr(worker.dailyWage)} <small>/ day</small></td><td>{inr(worker.dailyWage * 26)}</td><td className={worker.pendingWage ? 'wage-due' : 'muted-cell'}>{worker.pendingWage ? inr(worker.pendingWage) : '—'}</td><td><StatusBadge>{worker.pendingWage ? 'Payment pending' : 'Paid'}</StatusBadge></td></tr>)}
          {!rows.length && <tr><td colSpan="6"><EmptyState title="No wage records found" detail="Try another search or payment status." /></td></tr>}
        </tbody></table></div>
      </Panel>
      <p className="page-disclaimer"><Banknote size={14} /> Wage totals and worker records shown here are synthetic demonstration values.</p>
    </>
  )
}

export default WagesPage
