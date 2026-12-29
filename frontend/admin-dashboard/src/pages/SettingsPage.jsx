import { useState } from 'react'
import { Bell, Check, Globe2, LockKeyhole, Moon, Palette, ShieldCheck, Sun } from 'lucide-react'
import { PageHeading, Panel } from '../components/UI'

function SettingsPage({ theme, onThemeChange }) {
  const [emailAlerts, setEmailAlerts] = useState(() => localStorage.getItem('shramik-admin-email-alerts') !== 'false')
  const [reviewReminders, setReviewReminders] = useState(() => localStorage.getItem('shramik-admin-review-reminders') !== 'false')
  const [language, setLanguage] = useState(() => localStorage.getItem('shramik-admin-language') || 'English')
  const [saved, setSaved] = useState(false)

  function saveSettings() {
    localStorage.setItem('shramik-admin-email-alerts', String(emailAlerts))
    localStorage.setItem('shramik-admin-review-reminders', String(reviewReminders))
    localStorage.setItem('shramik-admin-language', language)
    setSaved(true)
    window.setTimeout(() => setSaved(false), 3000)
  }

  return (
    <>
      <PageHeading eyebrow="PORTAL PREFERENCES" title="Settings" description="Manage local display and notification preferences for this demonstration workspace." actions={<button className="button button-primary" onClick={saveSettings}>{saved ? <Check size={16} /> : null}{saved ? 'Preferences saved' : 'Save preferences'}</button>} />
      <div className="settings-layout">
        <div className="settings-main">
          <Panel title="Appearance" subtitle="Personalize how the administration portal looks">
            <div className="setting-row"><span className="setting-icon"><Palette size={17} /></span><div className="setting-copy"><strong>Interface theme</strong><small>Choose a comfortable display appearance.</small></div><div className="theme-choice"><button className={theme === 'light' ? 'selected' : ''} onClick={() => theme !== 'light' && onThemeChange()}><Sun size={15} /> Light</button><button className={theme === 'dark' ? 'selected' : ''} onClick={() => theme !== 'dark' && onThemeChange()}><Moon size={15} /> Dark</button></div></div>
            <div className="setting-row"><span className="setting-icon"><Globe2 size={17} /></span><div className="setting-copy"><strong>Preferred language</strong><small>Saved for future translated notices in this local demo.</small></div><select className="select" value={language} onChange={(event) => setLanguage(event.target.value)}><option>English</option><option>Hindi</option><option>Marathi</option><option>Gujarati</option></select></div>
          </Panel>
          <Panel title="Notifications" subtitle="Choose which reminders appear in your workspace">
            <div className="setting-row"><span className="setting-icon"><Bell size={17} /></span><div className="setting-copy"><strong>Administrative updates</strong><small>Receive alerts for reports and project milestones.</small></div><button className={`switch ${emailAlerts ? 'on' : ''}`} role="switch" aria-checked={emailAlerts} aria-label="Administrative updates" onClick={() => setEmailAlerts((value) => !value)}><i /></button></div>
            <div className="setting-row"><span className="setting-icon"><ShieldCheck size={17} /></span><div className="setting-copy"><strong>Priority case reminders</strong><small>Show reminders for pending worker protection cases.</small></div><button className={`switch ${reviewReminders ? 'on' : ''}`} role="switch" aria-checked={reviewReminders} aria-label="Priority case reminders" onClick={() => setReviewReminders((value) => !value)}><i /></button></div>
          </Panel>
        </div>
        <aside className="settings-aside"><Panel title="Administrator access"><div className="settings-profile"><span className="avatar large-avatar">AK</span><div><strong>Ananya Kapoor</strong><small>District Labour Office · Jaipur</small></div></div><div className="settings-access-row"><LockKeyhole size={15} /><span>Administrator role</span><strong>Active</strong></div><div className="settings-access-row"><ShieldCheck size={15} /><span>Data environment</span><strong>Demo only</strong></div></Panel><div className="settings-safety-note"><ShieldCheck size={17} /><strong>Privacy-first demonstration</strong><p>This dashboard stores theme and preference choices only in this browser. It is not connected to an account service or government records.</p></div></aside>
      </div>
    </>
  )
}

export default SettingsPage
