import { useEffect, useState } from 'react'
import {
  ArrowRight,
  BadgeCheck,
  Bell,
  CalendarDays,
  ChevronRight,
  CircleHelp,
  ClipboardList,
  Clock3,
  FileText,
  HeartPulse,
  Home,
  Menu,
  Moon,
  ShieldCheck,
  Sun,
  UserRound,
  Wallet,
  X,
} from 'lucide-react'
import ComplaintForm from './components/ComplaintForm'
import VoiceAssistant from './components/VoiceAssistant'
import {
  AttendanceModule,
  ComplaintStatus,
  HelpModule,
  InjuryModule,
  NotificationsModule,
  ProfileModule,
  WelfareModule,
  WagesModule,
} from './components/WorkerModules'
import { workerService } from './services/workerService'
import './App.css'

const navigation = [
  { label: 'Overview', icon: Home, id: 'overview' },
  { label: 'My profile', icon: UserRound, id: 'profile' },
  { label: 'Attendance', icon: CalendarDays, id: 'attendance' },
  { label: 'My wages', icon: Wallet, id: 'wages' },
  { label: 'Complaints', icon: ClipboardList, id: 'complaints' },
  { label: 'Injury & insurance', icon: HeartPulse, id: 'injury' },
  { label: 'Welfare schemes', icon: BadgeCheck, id: 'welfare' },
  { label: 'Notifications', icon: Bell, id: 'notifications' },
  { label: 'Help & support', icon: CircleHelp, id: 'help' },
]

const sampleComplaint = {
  id: 'DEMO-CMP-01',
  title: 'Overtime wage discrepancy',
  employer: 'Demo Construction Co.',
  status: 'Under review',
}

const formattedToday = new Intl.DateTimeFormat('en-IN', {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  year: 'numeric',
}).format(new Date())

function Sidebar({ activeSection, onNavigate, isOpen, onClose }) {
  return (
    <>
      {isOpen && <button className="sidebar-backdrop" onClick={onClose} aria-label="Close navigation" />}
      <aside className={`sidebar ${isOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark"><ShieldCheck size={23} strokeWidth={1.7} /></div>
          <div>
            <span className="brand-name">shramik<span>ai</span></span>
            <span className="brand-caption">WORKER SUPPORT</span>
          </div>
          <button className="icon-button sidebar-close" onClick={onClose} aria-label="Close menu"><X size={19} /></button>
        </div>
        <div className="workspace-label">WORKER PORTAL</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navigation.map(({ label, icon: Icon, id }) => (
            <button
              className={`nav-link ${activeSection === id ? 'nav-link-active' : ''}`}
              key={id}
              onClick={() => onNavigate(id)}
              aria-current={activeSection === id ? 'page' : undefined}
            >
              <Icon size={18} strokeWidth={1.8} /><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="support-card">
            <span className="support-icon"><ShieldCheck size={17} /></span>
            <div><strong>Built for every worker</strong><small>Inclusive, fair &amp; accountable</small></div>
          </div>
          <div className="sidebar-profile">
            <div className="avatar avatar-small">WD</div>
            <div className="profile-copy"><strong>Worker Demo</strong><span>Sample profile · not authenticated</span></div>
          </div>
        </div>
      </aside>
    </>
  )
}

function MetricCard({ icon: Icon, label, value, note, tone }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${tone}`}><Icon size={19} strokeWidth={1.8} /></div>
      <div className="metric-heading">
        <span>{label}</span>
      </div>
      <strong className="metric-value">{value}</strong>
      <span className="metric-note">{note}</span>
    </article>
  )
}

function AttendancePreview() {
  return (
    <section className="panel attendance-panel">
      <div className="panel-heading compact-heading">
        <div className="section-title">
          <div className="section-icon attendance-icon"><CalendarDays size={18} /></div>
          <div><h2>This week</h2><p>Illustrative sample hours</p></div>
        </div>
        <span className="sample-tag"><span />Demo</span>
      </div>
      <div className="attendance-stats"><div><span>Hours logged</span><strong>43 <small>hrs</small></strong></div><div><span>Days present</span><strong>6 <small>/ 6</small></strong></div></div>
      <div className="attendance-chart" aria-label="Sample hours worked this week">
        {[['Mon', 8], ['Tue', 8], ['Wed', 6], ['Thu', 8], ['Fri', 8], ['Sat', 5], ['Sun', 0]].map(([day, hours]) => (
          <div className="chart-column" key={day}><div className="chart-track"><span className={hours === 0 ? 'bar-empty' : ''} style={{ height: `${Math.max((hours / 8) * 100, 4)}%` }} /></div><small>{day}</small></div>
        ))}
      </div>
      <div className="attendance-note"><span className="note-dot" /> Daily target <strong>8 hours</strong><span className="chart-legend">Sample data</span></div>
    </section>
  )
}

function BackendNotice({ status }) {
  const text = status === 'checking'
    ? 'Checking backend health…'
    : status === 'online'
      ? 'Backend is reachable. Worker records, authentication, and write APIs are not implemented.'
      : 'Backend health check unavailable. This dashboard is showing synthetic sample data only.'
  return (
    <div className={`backend-notice backend-${status}`} role="status">
      <span className="demo-dot" />
      <strong>Demonstration workspace</strong>
      <span className="notice-separator">·</span>
      <span>Synthetic data only</span>
      <span className="notice-separator">·</span>
      <span>{text}</span>
    </div>
  )
}

function App() {
  const [activeSection, setActiveSection] = useState('overview')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [language, setLanguage] = useState('Telugu')
  const [theme, setTheme] = useState('light')
  const [backendStatus, setBackendStatus] = useState('checking')

  useEffect(() => {
    const controller = new AbortController()
    workerService.getBackendHealth({ signal: controller.signal })
      .then((health) => setBackendStatus(health.status === 'ok' ? 'online' : 'unavailable'))
      .catch(() => {
        if (!controller.signal.aborted) setBackendStatus('unavailable')
      })
    return () => controller.abort()
  }, [])

  const navigateTo = (id) => {
    setActiveSection(id)
    setMobileMenuOpen(false)
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div className={`app-shell theme-${theme}`}>
      <Sidebar
        activeSection={activeSection}
        onNavigate={navigateTo}
        isOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />
      <main className="main-content">
        <header className="topbar">
          <div className="topbar-title">
            <button className="icon-button mobile-menu-button" onClick={() => setMobileMenuOpen(true)} aria-label="Open navigation"><Menu size={21} /></button>
            <div className="breadcrumb"><span>Worker portal</span><ChevronRight size={14} /><strong>My dashboard</strong></div>
          </div>
          <div className="topbar-right">
            <span className="today-date"><CalendarDays size={15} />{formattedToday}</span>
            <button className="icon-button" onClick={() => navigateTo('notifications')} aria-label="View notifications"><Bell size={18} /></button>
            <button className="icon-button theme-toggle" onClick={() => setTheme((value) => value === 'light' ? 'dark' : 'light')} aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}>
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            <div className="topbar-avatar" aria-label="Worker Demo profile">WD</div>
          </div>
        </header>

        <div className="dashboard-content">
          <BackendNotice status={backendStatus} />
          <section className="welcome-section" id="overview">
            <div className="welcome-copy">
              <div className="eyebrow"><span className="eyebrow-line" /> YOUR WORKER PORTAL</div>
              <h1>Welcome, Worker Demo <span>✦</span></h1>
              <p>Your dashboard preview uses synthetic examples, not personal or live records.</p>
            </div>
            <div className="welcome-decoration" aria-hidden="true">
              <div className="decoration-sun" /><div className="decoration-arch arch-one" /><div className="decoration-arch arch-two" />
              <div className="decoration-sparkle sparkle-one">✦</div><div className="decoration-sparkle sparkle-two">✧</div><span>“</span>
            </div>
          </section>

          <section className="metrics-grid" aria-label="Sample worker summary">
            <MetricCard icon={Wallet} label="Wages earned this month" value="₹18,060" note="21 days × sample daily rate ₹860" tone="metric-burgundy" />
            <MetricCard icon={Clock3} label="Pending wages" value="₹5,160" note="Sample only · not verified" tone="metric-sand" />
            <MetricCard icon={CalendarDays} label="Days present" value="21 days" note="December sample record" tone="metric-green" />
            <MetricCard icon={FileText} label="Complaint examples" value="1 sample" note="Not a filed complaint" tone="metric-blue" />
          </section>

          <div className="dashboard-grid">
            <div className="primary-column">
              <VoiceAssistant language={language} onLanguageChange={setLanguage} />
              <ComplaintForm />
            </div>
            <aside className="secondary-column">
              <ComplaintStatus complaint={sampleComplaint} />
              <AttendancePreview />
              <div className="rights-tip">
                <div className="tip-icon"><ShieldCheck size={18} /></div>
                <div><span>INFORMATION NOTICE</span><p>Wage rights and policy information will appear here only when verified sources are configured.</p><button type="button" onClick={() => navigateTo('welfare')}>Welfare information status <ArrowRight size={14} /></button></div>
              </div>
            </aside>
          </div>

          <div className="module-grid">
            <ProfileModule />
            <AttendanceModule />
            <WagesModule onReportWageIssue={() => navigateTo('complaints')} />
            <InjuryModule />
            <WelfareModule />
            <NotificationsModule />
            <HelpModule onAskAssistant={() => navigateTo('assistant')} />
          </div>
          <footer className="dashboard-footer"><span>© 2026 Shramik AI · Worker portal</span><span>Demonstration only · No live worker records are connected</span></footer>
        </div>
      </main>
    </div>
  )
}

export default App
