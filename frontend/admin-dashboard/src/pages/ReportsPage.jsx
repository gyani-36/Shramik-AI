import { useState } from 'react'
import { ArrowDownToLine, BarChart3, Banknote, CalendarCheck2, ClipboardList, FileBarChart2, Users } from 'lucide-react'
import { demoComplaints, demoWorkers } from '../data/mockData'
import { PageHeading, Panel } from '../components/UI'
import { downloadCsv } from '../services/exportCsv'

const reportDefinitions = [
  { title: 'Workforce register', detail: 'Worker IDs, assigned projects, preferred language and daily wage.', icon: Users, tone: 'burgundy', headers: ['Worker ID', 'Name', 'Phone', 'Project', 'Attendance', 'Daily wage INR'], rows: () => demoWorkers.map((worker) => [worker.id, worker.name, worker.phone, worker.project, worker.attendance, worker.dailyWage]) },
  { title: 'Attendance summary', detail: 'Demonstration roster attendance by worker and project.', icon: CalendarCheck2, tone: 'olive', headers: ['Worker ID', 'Name', 'Project', 'Attendance status'], rows: () => demoWorkers.map((worker) => [worker.id, worker.name, worker.project, worker.attendance]) },
  { title: 'Wage monitoring', detail: 'Daily wage rates and current pending amounts in the demo data.', icon: Banknote, tone: 'sand', headers: ['Worker ID', 'Name', 'Project', 'Daily wage INR', 'Pending INR'], rows: () => demoWorkers.map((worker) => [worker.id, worker.name, worker.project, worker.dailyWage, worker.pendingWage]) },
  { title: 'Complaints register', detail: 'Complaint categories, submitted dates, priorities and current status.', icon: ClipboardList, tone: 'terra', headers: ['Complaint ID', 'Worker', 'Worker ID', 'Category', 'Date', 'Priority', 'Status'], rows: () => demoComplaints.map((item) => [item.id, item.worker, item.workerId, item.category, item.date, item.priority, item.status]) },
]

function ReportsPage() {
  const [downloaded, setDownloaded] = useState('')

  function exportReport(report) {
    downloadCsv(report.headers, report.rows(), `shramik-${report.title.toLowerCase().replaceAll(' ', '-')}-${new Date().toISOString().slice(0, 10)}.csv`)
    setDownloaded(`${report.title} downloaded as a CSV.`)
    window.setTimeout(() => setDownloaded(''), 3500)
  }

  return (
    <>
      <PageHeading eyebrow="ADMINISTRATIVE RECORDS" title="Reports" description="Export demonstration summaries for workforce operations and case review." actions={<span className="report-period"><BarChart3 size={15} /> Reporting period · December 2026</span>} />
      <div className="report-notice"><FileBarChart2 size={17} /><span>Reports contain synthetic demonstration data only. Review and verify any exported information before operational use.</span></div>
      {downloaded && <div className="inline-notice">{downloaded}</div>}
      <div className="reports-grid">{reportDefinitions.map((report) => { const Icon = report.icon; return <Panel className="report-card" key={report.title}><div className={`report-icon ${report.tone}`}><Icon size={20} /></div><div className="report-card-copy"><h2>{report.title}</h2><p>{report.detail}</p></div><div className="report-card-bottom"><span>CSV · {report.rows().length} demo records</span><button className="button button-outline small-button" onClick={() => exportReport(report)}><ArrowDownToLine size={15} /> Download CSV</button></div></Panel> })}</div>
    </>
  )
}

export default ReportsPage
