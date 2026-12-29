import { useRef, useState } from 'react'
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Bell,
  BriefcaseBusiness,
  CalendarDays,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Clock3,
  FileCheck2,
  FileText,
  Headphones,
  Home,
  IndianRupee,
  Languages,
  Menu,
  Mic,
  Paperclip,
  Send,
  ShieldCheck,
  Sparkles,
  Upload,
  Wallet,
  X,
} from 'lucide-react'
import './App.css'

const navigation = [
  { label: 'Overview', icon: Home, id: 'overview' },
  { label: 'AI voice assistant', icon: Headphones, id: 'assistant' },
  { label: 'Wage complaints', icon: FileText, id: 'complaints' },
  { label: 'Attendance & wages', icon: CalendarDays, id: 'attendance' },
]

const weeklyAttendance = [
  { day: 'Mon', hours: 8 },
  { day: 'Tue', hours: 8 },
  { day: 'Wed', hours: 6 },
  { day: 'Thu', hours: 8 },
  { day: 'Fri', hours: 8 },
  { day: 'Sat', hours: 5 },
  { day: 'Sun', hours: 0 },
]

const initialComplaint = {
  id: 'WC-2026-0842',
  title: 'Overtime wages not paid',
  employer: 'Sri Lakshmi Constructions',
  date: '18 Dec 2026',
  status: 'Under review',
}

const formattedToday = new Intl.DateTimeFormat('en-IN', {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  year: 'numeric',
}).format(new Date())

const formatFileSize = (bytes) => {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function Sidebar({ activeSection, onNavigate, isOpen, onClose }) {
  return (
    <>
      {isOpen && <button className="sidebar-backdrop" onClick={onClose} aria-label="Close navigation" />}
      <aside className={`sidebar ${isOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark"><ShieldCheck size={23} strokeWidth={2.2} /></div>
          <div>
            <span className="brand-name">Shramik<span>AI</span></span>
            <span className="brand-caption">WORKER SUPPORT</span>
          </div>
          <button className="icon-button sidebar-close" onClick={onClose} aria-label="Close menu">
            <X size={19} />
          </button>
        </div>

        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navigation.map(({ label, icon: Icon, id }) => (
            <button
              className={`nav-link ${activeSection === id ? 'nav-link-active' : ''}`}
              key={id}
              onClick={() => onNavigate(id)}
            >
              <Icon size={19} strokeWidth={1.8} />
              <span>{label}</span>
              {id === 'complaints' && <span className="nav-count">1</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-help">
          <div className="help-icon"><CircleHelp size={18} /></div>
          <div>
            <strong>Need a hand?</strong>
            <span>We're here to help you.</span>
          </div>
          <ChevronRight className="help-arrow" size={16} />
        </div>

        <div className="sidebar-profile">
          <div className="avatar avatar-small">RK</div>
          <div className="profile-copy">
            <strong>Ravi Kumar</strong>
            <span>Construction worker</span>
          </div>
          <button className="icon-button profile-menu" aria-label="Profile options">
            <ChevronDown size={17} />
          </button>
        </div>
      </aside>
    </>
  )
}

function MetricCard({ icon: Icon, label, value, note, tone, change, direction }) {
  const ChangeIcon = direction === 'down' ? ArrowDownRight : ArrowUpRight
  return (
    <article className="metric-card">
      <div className={`metric-icon ${tone}`}><Icon size={19} strokeWidth={1.9} /></div>
      <div className="metric-heading">
        <span>{label}</span>
        {change && <span className={`metric-change ${direction === 'down' ? 'change-down' : ''}`}><ChangeIcon size={13} />{change}</span>}
      </div>
      <strong className="metric-value">{value}</strong>
      <span className="metric-note">{note}</span>
    </article>
  )
}

function AssistantPanel({ language, setLanguage, onToast }) {
  const [message, setMessage] = useState('')
  const [messages, setMessages] = useState([])
  const [isListening, setIsListening] = useState(false)
  const recognitionRef = useRef(null)

  const startVoiceInput = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      onToast('Voice input is not supported in this browser. You can type your question instead.')
      return
    }

    const recognition = new SpeechRecognition()
    recognition.lang = language === 'Telugu' ? 'te-IN' : 'en-IN'
    recognition.interimResults = true
    recognition.continuous = false
    recognition.onresult = (event) => {
      const transcript = Array.from(event.results).map((result) => result[0].transcript).join('')
      setMessage(transcript)
    }
    recognition.onend = () => setIsListening(false)
    recognition.onerror = () => {
      setIsListening(false)
      onToast('We could not hear that. Please try again or type your question.')
    }
    recognitionRef.current = recognition
    setIsListening(true)
    recognition.start()
  }

  const sendMessage = (event) => {
    event.preventDefault()
    const trimmedMessage = message.trim()
    if (!trimmedMessage) return

    const reply = language === 'Telugu'
      ? 'మీ పని గంటలు, జీతం లేదా ఫిర్యాదు గురించి నేను సహాయం చేయగలను. మీ వివరాలను కూడా చెప్పవచ్చు.'
      : language === 'Tenglish'
        ? 'Mee wages, work hours, leda complaint gurinchi help cheyyagalanu. Next em cheyyalo cheppandi.'
        : 'I can help you understand your wage rights, record work hours, or start a complaint. What would you like to do next?'
    setMessages((current) => [...current, { question: trimmedMessage, answer: reply }])
    setMessage('')
  }

  return (
    <section className="panel assistant-panel" id="assistant">
      <div className="panel-heading assistant-heading">
        <div className="section-title">
          <div className="section-icon assistant-icon"><Sparkles size={18} /></div>
          <div>
            <h2>AI voice assistant</h2>
            <p>Ask about your rights, wages, or work</p>
          </div>
        </div>
        <span className="online-badge"><span /> Ready to help</span>
      </div>

      <div className="assistant-body">
        <div className="assistant-intro">
          <div className="assistant-orbit"><div className="assistant-orbit-inner"><Headphones size={27} /></div></div>
          <div>
            <strong>Namaskaram, Ravi!</strong>
            <p>Speak naturally. I'm here to make work support simpler.</p>
          </div>
        </div>

        <div className="language-picker" aria-label="Assistant language">
          <Languages size={16} />
          {['Telugu', 'English', 'Tenglish'].map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setLanguage(option)}
              className={language === option ? 'language-active' : ''}
              aria-pressed={language === option}
            >
              {option}
            </button>
          ))}
        </div>

        {messages.length > 0 && (
          <div className="conversation" aria-live="polite">
            {messages.slice(-2).map((item, index) => (
              <div className="conversation-pair" key={`${item.question}-${index}`}>
                <p className="worker-message">{item.question}</p>
                <p className="assistant-message">{item.answer}</p>
              </div>
            ))}
          </div>
        )}

        <div className="voice-controls">
          <button
            type="button"
            className={`mic-button ${isListening ? 'mic-listening' : ''}`}
            onClick={() => {
              if (isListening) recognitionRef.current?.stop()
              else startVoiceInput()
            }}
            aria-label={isListening ? 'Stop voice input' : 'Start voice input'}
          >
            {isListening ? <span className="listening-bars"><i /><i /><i /><i /></span> : <Mic size={22} />}
          </button>
          <strong>{isListening ? 'Listening…' : 'Tap to speak'}</strong>
          <span>{isListening ? 'Say a few words, then pause' : 'Or type your question below'}</span>
        </div>

        <form className="assistant-input" onSubmit={sendMessage}>
          <input
            aria-label="Ask the assistant a question"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Type your question here..."
          />
          <button type="submit" aria-label="Send question" disabled={!message.trim()}><Send size={17} /></button>
        </form>
        <span className="demo-caption">Demo assistant · Your conversations stay on this device</span>
      </div>
    </section>
  )
}

function ComplaintForm({ onToast, onComplaintAdded }) {
  const [files, setFiles] = useState([])
  const [category, setCategory] = useState('')
  const [description, setDescription] = useState('')
  const [amount, setAmount] = useState('')
  const [employer, setEmployer] = useState('')
  const fileInputRef = useRef(null)

  const addFiles = (event) => {
    const selectedFiles = Array.from(event.target.files || [])
    setFiles((current) => [...current, ...selectedFiles])
    event.target.value = ''
  }

  const removeFile = (name) => {
    setFiles((current) => {
      const index = current.findIndex((file) => file.name === name)
      return index < 0 ? current : current.filter((_, fileIndex) => fileIndex !== index)
    })
  }

  const submitComplaint = (event) => {
    event.preventDefault()
    const complaint = {
      id: `WC-2026-${String(Date.now()).slice(-4)}`,
      title: category,
      employer: employer || 'Employer not specified',
      date: new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }).format(new Date()),
      status: 'Submitted',
    }
    onComplaintAdded(complaint)
    onToast(`Your demo complaint ${complaint.id} has been registered on this device.`)
    setCategory('')
    setDescription('')
    setAmount('')
    setEmployer('')
    setFiles([])
    event.currentTarget.reset()
  }

  return (
    <section className="panel complaint-panel" id="complaints">
      <div className="panel-heading">
        <div className="section-title">
          <div className="section-icon complaint-icon"><FileText size={18} /></div>
          <div>
            <h2>Register a wage complaint</h2>
            <p>Tell us what happened. We'll help you take the next step.</p>
          </div>
        </div>
        <span className="step-label"><span>1</span> of 3</span>
      </div>
      <form className="complaint-form" onSubmit={submitComplaint}>
        <div className="form-grid">
          <label className="field">
            <span>What is the issue? <b>*</b></span>
            <select required value={category} onChange={(event) => setCategory(event.target.value)}>
              <option value="" disabled>Select a complaint type</option>
              <option>Wages not paid</option>
              <option>Overtime wages not paid</option>
              <option>Wages paid below agreed rate</option>
              <option>Unfair deduction from wages</option>
              <option>Other work-related issue</option>
            </select>
          </label>
          <label className="field">
            <span>Employer or worksite</span>
            <input value={employer} onChange={(event) => setEmployer(event.target.value)} placeholder="e.g. Sri Lakshmi Constructions" />
          </label>
        </div>
        <div className="form-grid form-grid-bottom">
          <label className="field">
            <span>Amount owed (if known)</span>
            <div className="input-with-icon"><IndianRupee size={16} /><input type="number" min="0" value={amount} onChange={(event) => setAmount(event.target.value)} placeholder="0" /></div>
          </label>
          <label className="field">
            <span>Describe what happened <b>*</b></span>
            <textarea required value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Share dates, hours worked, or anything else that may help..." rows="3" />
          </label>
        </div>
        <div className="upload-row">
          <div className="upload-copy">
            <span className="upload-icon"><Paperclip size={17} /></span>
            <div><strong>Add evidence <span>(optional)</span></strong><small>Photos, payslips, or messages · PDF, JPG, PNG</small></div>
          </div>
          <input ref={fileInputRef} className="visually-hidden" type="file" accept=".pdf,.jpg,.jpeg,.png" multiple onChange={addFiles} aria-label="Choose evidence files" />
          <button type="button" className="button button-outline upload-button" onClick={() => fileInputRef.current?.click()}><Upload size={15} /> Choose files</button>
        </div>
        {files.length > 0 && (
          <ul className="file-list">
            {files.map((file, index) => (
              <li key={`${file.name}-${index}`}>
                <FileCheck2 size={16} /><span>{file.name}<small>{formatFileSize(file.size)}</small></span>
                <button type="button" onClick={() => removeFile(file.name)} aria-label={`Remove ${file.name}`}><X size={15} /></button>
              </li>
            ))}
          </ul>
        )}
        <div className="form-footer">
          <span><ShieldCheck size={15} /> Your information is private and secure</span>
          <button className="button button-primary" type="submit">Submit complaint <ArrowRight size={16} /></button>
        </div>
      </form>
    </section>
  )
}

function ComplaintStatus({ complaint }) {
  return (
    <section className="panel status-panel">
      <div className="panel-heading compact-heading">
        <div className="section-title">
          <div className="section-icon status-icon"><FileCheck2 size={18} /></div>
          <div><h2>Complaint status</h2><p>Your latest case update</p></div>
        </div>
      </div>
      <div className="case-summary">
        <div>
          <span className="case-id">{complaint.id}</span>
          <h3>{complaint.title}</h3>
          <p>{complaint.employer}</p>
        </div>
        <span className={`status-pill ${complaint.status === 'Submitted' ? 'status-submitted' : ''}`}><span />{complaint.status}</span>
      </div>
      <div className="case-progress" aria-label={`Complaint status: ${complaint.status}`}>
        <div className="progress-step progress-complete"><span><Check size={12} /></span><small>Submitted</small></div>
        <div className={`progress-line ${complaint.status !== 'Submitted' ? 'line-complete' : ''}`} />
        <div className={`progress-step ${complaint.status !== 'Submitted' ? 'progress-complete' : 'progress-current'}`}>
          <span>{complaint.status !== 'Submitted' ? <Check size={12} /> : '2'}</span><small>Under review</small>
        </div>
        <div className="progress-line" />
        <div className="progress-step"><span>3</span><small>Resolution</small></div>
      </div>
      <div className="case-footer"><span><Clock3 size={14} /> Last updated {complaint.date}</span></div>
    </section>
  )
}

function AttendanceCard() {
  return (
    <section className="panel attendance-panel" id="attendance">
      <div className="panel-heading compact-heading">
        <div className="section-title">
          <div className="section-icon attendance-icon"><CalendarDays size={18} /></div>
          <div><h2>Attendance & wages</h2><p>Your work at a glance</p></div>
        </div>
        <span className="period-label">This week</span>
      </div>
      <div className="attendance-stats">
        <div><span>Days worked</span><strong>6 <small>/ 6</small></strong></div>
        <div><span>Hours logged</span><strong>43 <small>hrs</small></strong></div>
        <div><span>Wages earned</span><strong>₹5,160</strong></div>
      </div>
      <div className="attendance-chart" aria-label="Hours worked each day this week">
        {weeklyAttendance.map(({ day, hours }) => (
          <div className="chart-column" key={day}>
            <div className="chart-track"><span className={hours === 0 ? 'bar-empty' : ''} style={{ height: `${Math.max((hours / 8) * 100, 4)}%` }} /></div>
            <small>{day}</small>
          </div>
        ))}
      </div>
      <div className="attendance-note"><span className="note-dot" /> Daily target <strong>8 hours</strong><span className="chart-legend">Logged hours</span></div>
    </section>
  )
}

function App() {
  const [activeSection, setActiveSection] = useState('overview')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [language, setLanguage] = useState('Telugu')
  const [complaint, setComplaint] = useState(initialComplaint)
  const [toast, setToast] = useState('')

  const showToast = (message) => {
    setToast(message)
    window.setTimeout(() => setToast(''), 4500)
  }

  const navigateTo = (id) => {
    setActiveSection(id)
    setMobileMenuOpen(false)
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div className="app-shell">
      <Sidebar
        activeSection={activeSection}
        onNavigate={navigateTo}
        isOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />
      <main className="main-content">
        <header className="topbar">
          <button className="icon-button mobile-menu-button" onClick={() => setMobileMenuOpen(true)} aria-label="Open navigation"><Menu size={21} /></button>
          <div className="breadcrumb"><span>Worker portal</span><ChevronRight size={14} /><strong>My dashboard</strong></div>
          <div className="topbar-right">
            <span className="today-date"><CalendarDays size={15} />{formattedToday}</span>
            <button className="icon-button notification-button" aria-label="Notifications" onClick={() => showToast('You’re all caught up. New case updates will appear here.')}><Bell size={18} /><i /></button>
            <div className="topbar-avatar">RK</div>
          </div>
        </header>

        <div className="dashboard-content">
          <section className="welcome-section" id="overview">
            <div className="welcome-copy">
              <div className="eyebrow"><span className="eyebrow-line" /> YOUR WORK, YOUR RIGHTS</div>
              <h1>Hello, Ravi <span>✦</span></h1>
              <p>Here’s what’s happening with your work this week.</p>
            </div>
            <div className="welcome-decoration" aria-hidden="true">
              <div className="decoration-sun" />
              <div className="decoration-arch arch-one" />
              <div className="decoration-arch arch-two" />
              <div className="decoration-sparkle sparkle-one">✦</div>
              <div className="decoration-sparkle sparkle-two">✧</div>
              <span>“</span>
            </div>
          </section>

          <section className="metrics-grid" aria-label="Weekly summary">
            <MetricCard icon={Wallet} label="Wages this month" value="₹20,640" note="Expected by 31 Dec" tone="metric-burgundy" change="12%" />
            <MetricCard icon={Clock3} label="Hours this week" value="43 hrs" note="Across 6 working days" tone="metric-sand" change="5 hrs" />
            <MetricCard icon={BriefcaseBusiness} label="Days worked" value="21 days" note="This month so far" tone="metric-green" direction="down" />
            <MetricCard icon={FileText} label="Open complaints" value={complaint.status === 'Submitted' ? '2 cases' : '1 case'} note="1 update needs your attention" tone="metric-blue" />
          </section>

          <div className="dashboard-grid">
            <div className="primary-column">
              <AssistantPanel language={language} setLanguage={setLanguage} onToast={showToast} />
              <ComplaintForm onToast={showToast} onComplaintAdded={setComplaint} />
            </div>
            <aside className="secondary-column">
              <ComplaintStatus complaint={complaint} />
              <AttendanceCard />
              <div className="rights-tip">
                <div className="tip-icon"><Sparkles size={18} /></div>
                <div><span>KNOW YOUR RIGHTS</span><p>You deserve to be paid for every hour you work, including overtime.</p><button type="button" onClick={() => showToast('You are entitled to agreed wages for every hour worked, including overtime.')} >Learn about wage rights <ArrowRight size={14} /></button></div>
              </div>
            </aside>
          </div>
          <footer className="dashboard-footer"><span>Made for workers, with care.</span><span>Demo dashboard · Information shown is sample data</span></footer>
        </div>
      </main>
      {toast && (
        <div className="toast-message" role="status">
          <CheckCircle2 size={19} /><span>{toast}</span><button onClick={() => setToast('')} aria-label="Dismiss message"><X size={16} /></button>
        </div>
      )}
    </div>
  )
}

export default App
