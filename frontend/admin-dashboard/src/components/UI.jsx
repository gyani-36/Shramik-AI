import { X } from 'lucide-react'

export function PageHeading({ eyebrow, title, description, actions }) {
  return (
    <div className="page-heading">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  )
}

export function Panel({ title, subtitle, action, className = '', children }) {
  return (
    <section className={`panel ${className}`}>
      {(title || action) && (
        <div className="panel-heading">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p>{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

export function StatCard({ label, value, change, icon: Icon, tone = 'burgundy' }) {
  return (
    <article className="stat-card">
      <div className={`stat-icon ${tone}`}><Icon size={19} strokeWidth={1.8} /></div>
      <div className="stat-copy">
        <span>{label}</span>
        <strong>{value}</strong>
        {change && <small>{change}</small>}
      </div>
      <span className={`stat-orbit ${tone}`} aria-hidden="true" />
    </article>
  )
}

export function StatusBadge({ children }) {
  const value = String(children ?? '').toLowerCase().replaceAll(' ', '-')
  return <span className={`status-badge ${value}`}>{children}</span>
}

export function ProgressBar({ value, tone = 'burgundy' }) {
  return (
    <div
      className={`progress-track ${tone}`}
      role="progressbar"
      aria-valuenow={value}
      aria-valuemin="0"
      aria-valuemax="100"
      aria-label={`${value}% complete`}
    >
      <span style={{ width: `${value}%` }} />
    </div>
  )
}

export function Modal({ title, onClose, children, size = '' }) {
  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section className={`modal ${size}`} role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div className="modal-heading">
          <h2 id="modal-title">{title}</h2>
          <button className="icon-button subtle" onClick={onClose} aria-label="Close dialog"><X size={19} /></button>
        </div>
        {children}
      </section>
    </div>
  )
}

export function SearchField({ value, onChange, placeholder = 'Search...' }) {
  return (
    <label className="table-search">
      <span className="sr-only">{placeholder}</span>
      <input value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} />
    </label>
  )
}

export function EmptyState({ title, detail }) {
  return <div className="empty-state"><strong>{title}</strong><span>{detail}</span></div>
}
