export const demoWorkers = [
  { id: 'SHR-24018', name: 'Meena Kumari', phone: '+91 98765 21041', project: 'Jaipur Ring Road', attendance: 'Present', dailyWage: 720, pendingWage: 0, joined: '2024-06-12', language: 'Hindi' },
  { id: 'SHR-24019', name: 'Ramesh Yadav', phone: '+91 98765 21042', project: 'Jaipur Ring Road', attendance: 'Present', dailyWage: 850, pendingWage: 1700, joined: '2024-05-04', language: 'Hindi' },
  { id: 'SHR-24020', name: 'Saira Bano', phone: '+91 98765 21043', project: 'Indore Water Works', attendance: 'Absent', dailyWage: 680, pendingWage: 0, joined: '2024-08-19', language: 'Urdu' },
  { id: 'SHR-24021', name: 'Arjun Singh', phone: '+91 98765 21044', project: 'Pune Metro Phase II', attendance: 'Present', dailyWage: 900, pendingWage: 2700, joined: '2024-03-22', language: 'Marathi' },
  { id: 'SHR-24022', name: 'Lakshmi Devi', phone: '+91 98765 21045', project: 'Indore Water Works', attendance: 'On leave', dailyWage: 700, pendingWage: 0, joined: '2024-07-02', language: 'Hindi' },
  { id: 'SHR-24023', name: 'Salim Khan', phone: '+91 98765 21046', project: 'Pune Metro Phase II', attendance: 'Present', dailyWage: 820, pendingWage: 820, joined: '2024-02-11', language: 'Urdu' },
  { id: 'SHR-24024', name: 'Kavita Patel', phone: '+91 98765 21047', project: 'Surat Housing Cluster', attendance: 'Present', dailyWage: 750, pendingWage: 0, joined: '2024-09-10', language: 'Gujarati' },
  { id: 'SHR-24025', name: 'Deepak Verma', phone: '+91 98765 21048', project: 'Jaipur Ring Road', attendance: 'Present', dailyWage: 780, pendingWage: 1560, joined: '2024-04-28', language: 'Hindi' },
  { id: 'SHR-24026', name: 'Farida Sheikh', phone: '+91 98765 21049', project: 'Surat Housing Cluster', attendance: 'Absent', dailyWage: 700, pendingWage: 2100, joined: '2024-06-30', language: 'Gujarati' },
  { id: 'SHR-24027', name: 'Mohan Das', phone: '+91 98765 21050', project: 'Indore Water Works', attendance: 'Present', dailyWage: 760, pendingWage: 0, joined: '2024-01-15', language: 'Hindi' },
  { id: 'SHR-24028', name: 'Pooja Rathore', phone: '+91 98765 21051', project: 'Pune Metro Phase II', attendance: 'Present', dailyWage: 720, pendingWage: 1440, joined: '2024-08-04', language: 'Marathi' },
  { id: 'SHR-24029', name: 'Imran Ali', phone: '+91 98765 21052', project: 'Surat Housing Cluster', attendance: 'On leave', dailyWage: 820, pendingWage: 0, joined: '2024-07-25', language: 'Urdu' },
]

export const demoProjects = [
  { id: 'PRJ-081', name: 'Jaipur Ring Road', location: 'Jaipur, Rajasthan', workers: 186, start: '2025-11-01', end: '2026-08-30', progress: 68, status: 'On track', color: 'burgundy' },
  { id: 'PRJ-076', name: 'Pune Metro Phase II', location: 'Pune, Maharashtra', workers: 243, start: '2025-08-15', end: '2027-02-28', progress: 42, status: 'On track', color: 'sand' },
  { id: 'PRJ-092', name: 'Indore Water Works', location: 'Indore, Madhya Pradesh', workers: 124, start: '2026-01-10', end: '2026-12-15', progress: 31, status: 'Needs attention', color: 'olive' },
  { id: 'PRJ-064', name: 'Surat Housing Cluster', location: 'Surat, Gujarat', workers: 198, start: '2025-06-01', end: '2026-11-30', progress: 79, status: 'On track', color: 'terra' },
]

export const demoComplaints = [
  { id: 'CMP-2026-0418', worker: 'Ramesh Yadav', workerId: 'SHR-24019', category: 'Wage discrepancy', description: 'Overtime for 2 shifts is missing from the February wage statement.', date: '2026-12-28', priority: 'High', status: 'Pending', evidence: true, analysis: 'Submitted wage record appears lower than reported overtime. Verify attendance and approved shift log before action.' },
  { id: 'CMP-2026-0417', worker: 'Farida Sheikh', workerId: 'SHR-24026', category: 'Delayed salary', description: 'November wages have not reached my bank account. Other workers on the site report the same delay.', date: '2026-12-27', priority: 'High', status: 'Under Review', evidence: true, analysis: 'Multiple reports may indicate a site-wide payment delay. Check disbursement confirmation for the project.' },
  { id: 'CMP-2026-0416', worker: 'Arjun Singh', workerId: 'SHR-24021', category: 'Workplace safety', description: 'Protective railing is missing beside the elevated work platform on section C.', date: '2026-12-26', priority: 'Urgent', status: 'Under Review', evidence: true, analysis: 'Potential fall hazard reported with photo evidence. Escalate for an immediate on-site safety check.' },
  { id: 'CMP-2026-0415', worker: 'Meena Kumari', workerId: 'SHR-24018', category: 'Attendance discrepancy', description: 'Marked absent on 22 December although I scanned in at the site gate.', date: '2026-12-25', priority: 'Medium', status: 'Pending', evidence: false, analysis: 'Cross-check the gate register and supervisor attendance submission for the reported date.' },
  { id: 'CMP-2026-0414', worker: 'Saira Bano', workerId: 'SHR-24020', category: 'Harassment', description: 'I would like to report repeated inappropriate comments by a site supervisor.', date: '2026-12-24', priority: 'Urgent', status: 'Under Review', evidence: false, analysis: 'Sensitive report. Limit access to authorized reviewers and follow the designated safeguarding process.' },
  { id: 'CMP-2026-0413', worker: 'Salim Khan', workerId: 'SHR-24023', category: 'Wage discrepancy', description: 'The daily rate on this month’s statement differs from the rate in my joining letter.', date: '2026-12-22', priority: 'Medium', status: 'Resolved', evidence: true, analysis: 'Rate mismatch reported. Compare signed wage terms with the submitted payroll record.' },
]

export const attendanceTrend = Array.from({ length: 30 }, (_, index) => {
  const date = new Date(2026, 11, index + 1)
  const wave = Math.sin(index * 0.72) * 2.4
  const present = Math.round(88 + wave + (index % 5 === 0 ? -3 : 1))
  return {
    day: date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }),
    present,
    absent: Math.max(4, 100 - present - 5),
  }
})

export const attendanceDistribution = [
  { name: 'Present', value: 78, color: '#641E2B' },
  { name: 'Absent', value: 14, color: '#D9BFA3' },
  { name: 'On leave', value: 8, color: '#89917A' },
]

export const demoActivity = [
  { icon: 'worker', title: 'New worker registered', detail: 'Ravi Prakash · Pune Metro Phase II', time: '12 min ago' },
  { icon: 'complaint', title: 'Complaint moved to review', detail: 'CMP-2026-0417 · Delayed salary', time: '38 min ago' },
  { icon: 'wage', title: 'Wage batch approved', detail: 'Surat Housing Cluster · December', time: '1 hr ago' },
  { icon: 'project', title: 'Project milestone updated', detail: 'Jaipur Ring Road · 68% complete', time: '2 hrs ago' },
]

export const demoInsights = [
  { type: 'Wage review', title: '4 wage records need a closer look', detail: 'Reported overtime and submitted wage totals differ for a small group at Jaipur Ring Road.', priority: 'High', icon: 'wage' },
  { type: 'Attendance pattern', title: 'Attendance has dipped at Indore Water Works', detail: 'The last 7-day average is below the project’s 30-day pattern. Confirm roster changes with the site lead.', priority: 'Medium', icon: 'attendance' },
  { type: 'Safety alert', title: 'Reported platform railing concern', detail: 'A worker-submitted safety concern is awaiting an on-site verification.', priority: 'Urgent', icon: 'safety' },
  { type: 'Compliance watch', title: '2 project documents nearing review date', detail: 'Review the statutory document checklist for Pune Metro Phase II before the next reporting cycle.', priority: 'Medium', icon: 'compliance' },
]

export const dashboardTotals = {
  registeredWorkers: '2,486',
  presentToday: '1,942',
  pendingComplaints: '18',
  activeProjects: '12',
}
