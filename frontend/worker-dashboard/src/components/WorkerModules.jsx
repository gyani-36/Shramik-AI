import {
  ArrowRight,
  BadgeCheck,
  Banknote,
  CalendarDays,
  CheckCircle2,
  CircleHelp,
  Clock3,
  FileText,
  HardHat,
  HeartPulse,
  MapPin,
  ShieldCheck,
  Sparkles,
  UserRound,
  Wallet,
} from 'lucide-react'

function ModuleHeading({ icon: Icon, title, description, id, action }) {
  return (
    <div className="module-heading" id={id}>
      <div className="section-title">
        <div className="section-icon module-icon"><Icon size={18} /></div>
        <div><h2>{title}</h2><p>{description}</p></div>
      </div>
      {action}
    </div>
  )
}

function SampleTag() {
  return <span className="sample-tag"><span />Sample data</span>
}

export function ProfileModule() {
  return (
    <section className="panel module-panel" id="profile">
      <ModuleHeading icon={UserRound} title="My profile" description="Worker information · sample profile" />
      <div className="profile-summary">
        <div className="profile-avatar">WD</div>
        <div><h3>Worker Demo</h3><span>Construction worker <span className="profile-divider">·</span> Demo worker ID: WKR-DEMO-001</span></div>
        <SampleTag />
      </div>
      <dl className="profile-details">
        <div><dt>Mobile</dt><dd>+91 ••••• 2345 <small>sample</small></dd></div>
        <div><dt>Address</dt><dd>Sample worker address</dd></div>
        <div><dt>District</dt><dd>Hyderabad, Telangana <small>sample</small></dd></div>
        <div><dt>Employer / contractor</dt><dd>Demo Construction Co.</dd></div>
        <div><dt>Current project</dt><dd>Riverfront Housing Project</dd></div>
        <div><dt>Skill category</dt><dd>General construction worker</dd></div>
        <div><dt>Employment type</dt><dd>Daily wage <small>sample</small></dd></div>
        <div><dt>Registration</dt><dd>Demo record · not verified</dd></div>
      </dl>
      <div className="module-notice"><ShieldCheck size={16} /><span>Profile records and editing are unavailable until worker authentication and profile APIs are implemented.</span></div>
    </section>
  )
}

const calendarDays = [
  { day: 'Mon', hours: '8h', state: 'present' },
  { day: 'Tue', hours: '8h', state: 'present' },
  { day: 'Wed', hours: '6h', state: 'present' },
  { day: 'Thu', hours: '8h', state: 'present' },
  { day: 'Fri', hours: '8h', state: 'present' },
  { day: 'Sat', hours: '5h', state: 'present' },
  { day: 'Sun', hours: '—', state: 'off' },
]

export function AttendanceModule() {
  return (
    <section className="panel module-panel" id="attendance">
      <ModuleHeading
        icon={CalendarDays}
        title="My attendance"
        description="Attendance summary · illustrative sample records"
        action={<span className="sample-tag"><span />December 2026</span>}
      />
      <div className="attendance-banner">
        <div className="today-status"><span className="attendance-check"><CheckCircle2 size={17} /></span><div><span>Today's attendance</span><strong>Present <small>· sample record</small></strong></div></div>
        <span className="attendance-date">Tuesday, 29 December</span>
      </div>
      <div className="module-stat-grid">
        <div><span>Present days</span><strong>21</strong></div>
        <div><span>Absent days</span><strong>1</strong></div>
        <div><span>Leave days</span><strong>1</strong></div>
        <div><span>Hours this week</span><strong>43 <small>hrs</small></strong></div>
      </div>
      <div className="week-attendance">
        {calendarDays.map(({ day, hours, state }) => (
          <div className="week-day" key={day}>
            <span>{day}</span><strong className={`week-day-mark ${state}`}>{state === 'present' ? <CheckCircle2 size={16} /> : <span>—</span>}</strong><small>{hours}</small>
          </div>
        ))}
      </div>
      <div className="module-notice"><CalendarDays size={16} /><span>Attendance history, calendar and discrepancy reports are not connected to a worker API.</span></div>
    </section>
  )
}

const paymentRows = [
  { period: 'December · sample', amount: '₹12,900', status: 'Paid', date: '20 Dec 2026' },
  { period: 'December balance · sample', amount: '₹5,160', status: 'Pending', date: 'Not recorded' },
  { period: 'November · sample', amount: '₹18,060', status: 'Paid', date: '30 Nov 2026' },
]

export function WagesModule({ onReportWageIssue }) {
  return (
    <section className="panel module-panel" id="wages">
      <ModuleHeading
        icon={Wallet}
        title="My wages"
        description="Wage summary and payment history · sample data"
        action={<button className="button button-outline small-button" type="button" onClick={onReportWageIssue}><FileText size={14} /> Report wage problem</button>}
      />
      <div className="wage-summary">
        <div className="wage-total"><span>Total wages earned this month</span><strong>₹18,060</strong><small>21 days × sample daily rate ₹860</small></div>
        <div><span>Paid wages</span><strong>₹12,900</strong><small>Sample payment record</small></div>
        <div><span>Pending wages</span><strong>₹5,160</strong><small>Not verified with employer</small></div>
      </div>
      <div className="payment-table-wrap">
        <table className="payment-table">
          <thead><tr><th>Payment period</th><th>Amount</th><th>Status</th><th>Payment date</th></tr></thead>
          <tbody>{paymentRows.map((row) => (
            <tr key={row.period}><td>{row.period}</td><td>{row.amount}</td><td><span className={`payment-status ${row.status.toLowerCase()}`}>{row.status}</span></td><td>{row.date}</td></tr>
          ))}</tbody>
        </table>
      </div>
      <div className="module-notice"><Banknote size={16} /><span>Wages and payment history shown here are synthetic examples, not current or verified payment records.</span></div>
    </section>
  )
}

export function InjuryModule() {
  return (
    <section className="panel module-panel" id="injury">
      <ModuleHeading icon={HeartPulse} title="Injury & insurance assistance" description="Safety support and claim information" />
      <div className="safety-card">
        <div className="safety-icon"><HeartPulse size={21} /></div>
        <div><strong>Need urgent medical help?</strong><p>Contact local emergency services or go to the nearest medical facility. This dashboard is not an emergency service.</p></div>
      </div>
      <div className="module-empty">
        <div className="empty-icon"><HardHat size={20} /></div>
        <strong>Incident reporting is not connected</strong>
        <p>The backend does not currently provide injury-reporting or insurance-claim endpoints. No incident details or medical information are collected here.</p>
        <span>Coverage, eligibility and claim approval cannot be confirmed by this dashboard.</span>
      </div>
    </section>
  )
}

export function WelfareModule() {
  return (
    <section className="panel module-panel" id="welfare">
      <ModuleHeading icon={BadgeCheck} title="Welfare schemes" description="Verified worker-support information only" />
      <div className="module-empty">
        <div className="empty-icon"><ShieldCheck size={20} /></div>
        <strong>No verified scheme information is configured</strong>
        <p>There are no reviewed scheme details, eligibility rules, required documents, or official sources available in this project yet.</p>
        <span>We won't show unverified benefits or make eligibility promises.</span>
      </div>
    </section>
  )
}

export function NotificationsModule() {
  return (
    <section className="panel module-panel" id="notifications">
      <ModuleHeading icon={Sparkles} title="Notifications" description="Updates from your work and support team" />
      <div className="module-empty notifications-empty">
        <div className="empty-icon"><Clock3 size={20} /></div>
        <strong>Live notifications are unavailable</strong>
        <p>Complaint, wage, attendance, injury, and admin updates require shared backend APIs and worker authentication.</p>
        <span>No live record updates are being shown.</span>
      </div>
    </section>
  )
}

export function HelpModule({ onAskAssistant }) {
  return (
    <section className="panel module-panel" id="help">
      <ModuleHeading icon={CircleHelp} title="Help & support" description="Find your way around the worker portal" />
      <div className="help-options">
        <button type="button" onClick={onAskAssistant}><span className="help-option-icon"><Sparkles size={17} /></span><span><strong>Open the voice assistant</strong><small>Browser speech-to-text is available where supported. AI replies are not configured.</small></span><ArrowRight size={16} /></button>
        <div><span className="help-option-icon"><FileText size={17} /></span><span><strong>Preparing a complaint</strong><small>Describe the issue, add relevant dates and worksite details, then review the draft.</small></span></div>
        <div><span className="help-option-icon"><MapPin size={17} /></span><span><strong>Need immediate assistance?</strong><small>For emergencies, contact local emergency services or visit a nearby medical facility.</small></span></div>
      </div>
    </section>
  )
}

export function ComplaintStatus({ complaint }) {
  return (
    <section className="panel status-panel">
      <div className="panel-heading compact-heading">
        <div className="section-title">
          <div className="section-icon status-icon"><FileText size={18} /></div>
          <div><h2>Complaint status</h2><p>Illustrative sample · not a filed case</p></div>
        </div>
        <SampleTag />
      </div>
      <div className="case-summary">
        <div><span className="case-id">{complaint.id}</span><h3>{complaint.title}</h3><p>{complaint.employer}</p></div>
        <span className="status-pill"><span />{complaint.status}</span>
      </div>
      <div className="case-progress" aria-label="Illustrative complaint status">
        <div className="progress-step progress-complete"><span><CheckCircle2 size={12} /></span><small>Draft example</small></div>
        <div className="progress-line" />
        <div className="progress-step progress-current"><span>2</span><small>Review example</small></div>
        <div className="progress-line" />
        <div className="progress-step"><span>3</span><small>Resolution</small></div>
      </div>
      <div className="case-footer"><span><Clock3 size={14} /> No live complaint status available</span></div>
    </section>
  )
}
