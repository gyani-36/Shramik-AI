import { useEffect, useMemo, useState } from 'react'
import { lazy, Suspense } from 'react'
import { NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity, Bell, BookOpen, BriefcaseBusiness, CalendarCheck2, ChevronDown, ChevronLeft, ChevronRight, CircleDollarSign, ClipboardList, FileBarChart2, HeartPulse,
  LayoutDashboard, Menu, Moon, Search, Settings, ShieldCheck, Sun, Users, X,
} from 'lucide-react'
import { demoComplaints, demoProjects, demoWorkers } from '../data/mockData'
import { demoClaims, demoInjuryCases } from '../data/injuryClaimsData'
import { demoPolicyDocuments } from '../data/policyKnowledgeData'
import { API_BASE_URL, API_FALLBACK_EVENT, API_MODE } from '../config.js'

const OverviewPage = lazy(() => import('../pages/OverviewPage'))
const WorkersPage = lazy(() => import('../pages/WorkersPage'))
const AttendancePage = lazy(() => import('../pages/AttendancePage'))
const ProjectsPage = lazy(() => import('../pages/ProjectsPage'))
const WagesPage = lazy(() => import('../pages/WagesPage'))
const ComplaintsPage = lazy(() => import('../pages/ComplaintsPage'))
const InsightsPage = lazy(() => import('../pages/InsightsPage'))
const ReportsPage = lazy(() => import('../pages/ReportsPage'))
const SettingsPage = lazy(() => import('../pages/SettingsPage'))
const InjuryClaimsPage = lazy(() => import('../pages/InjuryClaimsPage'))
const PolicyKnowledgePage = lazy(() => import('../pages/PolicyKnowledgePage'))

const navigation = [
  { label: 'Overview', path: '/', icon: LayoutDashboard },
  { label: 'Workers', path: '/workers', icon: Users },
  { label: 'Attendance', path: '/attendance', icon: CalendarCheck2 },
  { label: 'Projects', path: '/projects', icon: BriefcaseBusiness },
  { label: 'Wage monitoring', path: '/wages', icon: CircleDollarSign },
  { label: 'Complaints & grievances', path: '/complaints', icon: ClipboardList },
  { label: 'Injury & insurance claims', path: '/injury-claims', icon: HeartPulse },
  { label: 'Policy knowledge base', path: '/policies', icon: BookOpen },
  { label: 'AI insights', path: '/insights', icon: Activity },
  { label: 'Reports', path: '/reports', icon: FileBarChart2 },
  { label: 'Settings', path: '/settings', icon: Settings },
]

const notifications = [
  { title: 'Safety concern needs review', detail: 'CMP-2026-0416 · Pune Metro', color: 'urgent' },
  { title: 'Wage batch submitted', detail: 'Jaipur Ring Road · 24 workers', color: 'sand' },
  { title: 'Attendance report ready', detail: 'Surat Housing Cluster · Today', color: 'olive' },
]

function getPageTitle(pathname) {
  return navigation.find((item) => item.path === pathname)?.label ?? 'Overview'
}

function SearchResults({ query, onSelect }) {
  const searchResults = useMemo(() => {
    const text = query.trim().toLowerCase()
    if (!text) return []
    return [
      ...demoWorkers.filter((worker) => `${worker.name} ${worker.id} ${worker.project}`.toLowerCase().includes(text))
        .map((worker) => ({ title: worker.name, detail: `${worker.id} · ${worker.project}`, path: '/workers' })),
      ...demoComplaints.filter((item) => `${item.id} ${item.worker} ${item.category}`.toLowerCase().includes(text))
        .map((item) => ({ title: item.category, detail: `${item.id} · ${item.worker}`, path: '/complaints' })),
      ...demoInjuryCases.filter((item) => `${item.id} ${item.worker} ${item.workerId} ${item.employer} ${item.worksite}`.toLowerCase().includes(text))
        .map((item) => ({ title: item.worker, detail: `${item.id} · ${item.worksite}`, path: '/injury-claims' })),
      ...demoClaims.filter((item) => `${item.id} ${item.caseId} ${item.routeName}`.toLowerCase().includes(text))
        .map((item) => ({ title: item.id, detail: `${item.caseId} · ${item.routeName}`, path: '/injury-claims' })),
      ...demoPolicyDocuments.filter((item) => `${item.title} ${item.issuer} ${item.policyType}`.toLowerCase().includes(text))
        .map((item) => ({ title: item.title, detail: item.issuer, path: `/policies?policy=${encodeURIComponent(item.id)}` })),
      ...demoProjects.filter((project) => `${project.name} ${project.location}`.toLowerCase().includes(text))
        .map((project) => ({ title: project.name, detail: project.location, path: '/projects' })),
    ].slice(0, 6)
  }, [query])

  if (!query.trim()) return null
  return (
    <div className="search-results">
      {searchResults.length ? searchResults.map((result) => (
        <button key={`${result.path}-${result.title}-${result.detail}`} onClick={() => onSelect(result.path)}>
          <Search size={15} /><span><strong>{result.title}</strong><small>{result.detail}</small></span><ChevronRight size={15} />
        </button>
      )) : <p>No matching workers, cases, policies or projects.</p>}
    </div>
  )
}

function AppShell() {
  const location = useLocation()
  const navigate = useNavigate()
  const [theme, setTheme] = useState(() => localStorage.getItem('shramik-admin-theme') || 'light')
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => localStorage.getItem('shramik-admin-sidebar-collapsed') === 'true')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [fallbackServices, setFallbackServices] = useState([])
  const pageTitle = getPageTitle(location.pathname)

  useEffect(() => {
    function showFallbackWarning(event) {
      const service = event.detail?.service || 'A dashboard service'
      setFallbackServices((current) => current.includes(service) ? current : [...current, service])
    }

    window.addEventListener(API_FALLBACK_EVENT, showFallbackWarning)
    return () => window.removeEventListener(API_FALLBACK_EVENT, showFallbackWarning)
  }, [])

  function toggleTheme() {
    const next = theme === 'light' ? 'dark' : 'light'
    setTheme(next)
    localStorage.setItem('shramik-admin-theme', next)
  }

  function toggleSidebar() {
    const next = !sidebarCollapsed
    setSidebarCollapsed(next)
    localStorage.setItem('shramik-admin-sidebar-collapsed', String(next))
  }

  function selectSearchResult(path) {
    setSearchOpen(false)
    navigate(path)
  }

  return (
    <div className={`app-shell theme-${theme}`}>
      {mobileOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''} ${sidebarCollapsed ? 'is-collapsed' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><ShieldCheck size={23} strokeWidth={1.7} /></div>
          <div><strong>shramik<span>ai</span></strong><small>PUBLIC WORKS PORTAL</small></div>
          <button className="icon-button mobile-close" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X size={20} /></button>
        </div>
        <div className="workspace-label">ADMINISTRATION</div>
        <nav className="sidebar-nav" aria-label="Main navigation">
          {navigation.map(({ label, path, icon: Icon }) => (
            <NavLink key={path} to={path} end={path === '/'} title={sidebarCollapsed ? label : undefined} aria-label={label} onClick={() => setMobileOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <Icon size={18} strokeWidth={1.8} /><span>{label}</span>
              {path === '/complaints' && <i className="nav-count">18</i>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="support-card"><span className="support-icon"><ShieldCheck size={17} /></span><div><strong>Built for every worker</strong><small>Inclusive, fair &amp; accountable</small></div></div>
          <button className="sidebar-collapse" onClick={toggleSidebar} aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
            {sidebarCollapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
            <span>{sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}</span>
          </button>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="topbar-title">
            <button className="icon-button menu-button" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={21} /></button>
            <div className="breadcrumb"><span>Administration</span><ChevronRight size={14} /><strong>{pageTitle}</strong></div>
          </div>
          <div className="topbar-actions">
            <div className="global-search">
              <Search size={17} />
              <input
                value={search}
                onChange={(event) => { setSearch(event.target.value); setSearchOpen(true) }}
                onFocus={() => setSearchOpen(true)}
                onBlur={() => window.setTimeout(() => setSearchOpen(false), 120)}
                onKeyDown={(event) => { if (event.key === 'Escape') setSearchOpen(false) }}
                placeholder="Search workers, cases, projects..."
                aria-label="Search workers, cases and projects"
              />
              <kbd>⌘ K</kbd>
              {searchOpen && search && <SearchResults query={search} onSelect={selectSearchResult} />}
            </div>
            <div className="topbar-divider" />
            <div className="topbar-popover-wrap">
              <button className="icon-button notification-button" aria-label="Notifications" onClick={() => { setNotificationsOpen((value) => !value); setProfileOpen(false) }}>
                <Bell size={19} /><i />
              </button>
              {notificationsOpen && <div className="notification-popover"><div className="popover-heading"><strong>Notifications</strong><button onClick={() => setNotificationsOpen(false)}>Close</button></div>{notifications.map((item) => <div className="notification-row" key={item.title}><i className={item.color} /><span><strong>{item.title}</strong><small>{item.detail}</small></span></div>)}</div>}
            </div>
            <button className="icon-button theme-toggle" onClick={toggleTheme} aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}>
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            <div className="topbar-divider profile-divider" />
            <div className="topbar-popover-wrap">
              <button className="profile-button" aria-label="Administrator profile" onClick={() => { setProfileOpen((value) => !value); setNotificationsOpen(false) }}>
                <span className="avatar">AK</span><span className="profile-copy"><strong>Ananya Kapoor</strong><small>Administrator</small></span><ChevronDown size={15} />
              </button>
              {profileOpen && <div className="profile-popover"><strong>Ananya Kapoor</strong><small>District Labour Office · Jaipur</small><button onClick={() => { setProfileOpen(false); navigate('/settings') }}><Settings size={15} /> Account settings</button><div className="profile-demo-note">Demo profile · Authentication is not connected</div></div>}
            </div>
          </div>
        </header>
        <main className="main-content">
          <div className="demo-banner" role="status">
            <span className="demo-dot" />
            {API_MODE === 'demo'
              ? <>Demonstration workspace <span>·</span> Synthetic data only — not connected to live government records</>
              : API_MODE === 'api'
                ? <>API integration mode <span>·</span> Service-backed pages call {API_BASE_URL}; static demo sections remain synthetic</>
                : <>API with demo fallback <span>·</span> Unavailable documented endpoints may use local demo data</>}
          </div>
          {fallbackServices.length > 0 && (
            <div className="inline-notice error api-fallback-notice" role="alert">
              <span>{fallbackServices.join(', ')} could not reach a documented API endpoint. Local demo data/fallback is active; affected changes may be saved only in this browser.</span>
            </div>
          )}
          <Suspense fallback={<div className="page-loading">Preparing your workspace…</div>}>
            <div className="page-transition" key={location.pathname}>
              <Routes>
                <Route path="/" element={<OverviewPage search={search} />} />
                <Route path="/workers" element={<WorkersPage search={search} />} />
                <Route path="/attendance" element={<AttendancePage search={search} />} />
                <Route path="/projects" element={<ProjectsPage search={search} />} />
                <Route path="/wages" element={<WagesPage search={search} />} />
                <Route path="/complaints" element={<ComplaintsPage search={search} />} />
                <Route path="/injury-claims" element={<InjuryClaimsPage search={search} />} />
                <Route path="/policies" element={<PolicyKnowledgePage search={search} />} />
                <Route path="/insights" element={<InsightsPage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/settings" element={<SettingsPage theme={theme} onThemeChange={toggleTheme} />} />
                <Route path="*" element={<OverviewPage search={search} />} />
              </Routes>
            </div>
          </Suspense>
          <footer className="app-footer"><span>© 2026 Shramik AI · Public Works Administration</span><span>Privacy-first by design <ShieldCheck size={13} /></span></footer>
        </main>
      </div>
    </div>
  )
}

export default AppShell
