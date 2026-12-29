import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, RefreshCw, X } from 'lucide-react'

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
  const formattedValue = String(value)
  const numberParts = useMemo(() => formattedValue.match(/^([^\d]*)([\d,]+(?:\.\d+)?)(.*)$/), [formattedValue])
  const initialDisplay = numberParts
    ? `${numberParts[1]}0${numberParts[3]}`
    : formattedValue
  const [displayValue, setDisplayValue] = useState(() => (
    numberParts && window.matchMedia('(prefers-reduced-motion: reduce)').matches
      ? formattedValue
      : initialDisplay
  ))

  useEffect(() => {
    if (!numberParts || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined

    const target = Number(numberParts[2].replaceAll(',', ''))
    const precision = numberParts[2].includes('.') ? numberParts[2].split('.')[1].length : 0
    const formatter = new Intl.NumberFormat('en-IN', {
      minimumFractionDigits: precision,
      maximumFractionDigits: precision,
    })
    const start = performance.now()
    const duration = 850
    let frameId

    function animate(now) {
      const progress = Math.min((now - start) / duration, 1)
      const eased = 1 - ((1 - progress) ** 3)
      const current = formatter.format(target * eased)
      setDisplayValue(`${numberParts[1]}${current}${numberParts[3]}`)
      if (progress < 1) frameId = window.requestAnimationFrame(animate)
    }

    frameId = window.requestAnimationFrame(animate)
    return () => window.cancelAnimationFrame(frameId)
  }, [formattedValue, numberParts])

  return (
    <article className="stat-card">
      <div className={`stat-icon ${tone}`}><Icon size={19} strokeWidth={1.8} /></div>
      <div className="stat-copy">
        <span>{label}</span>
        <strong aria-label={formattedValue}><span aria-hidden="true">{displayValue}</span><span className="sr-only">{formattedValue}</span></strong>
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
  const dialogRef = useRef(null)
  const closeRef = useRef(onClose)

  useEffect(() => {
    closeRef.current = onClose
  }, [onClose])

  useEffect(() => {
    const previousFocus = document.activeElement
    const dialog = dialogRef.current
    dialog?.focus()

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        closeRef.current()
        return
      }

      if (event.key !== 'Tab' || !dialog) return
      const focusable = [...dialog.querySelectorAll('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href], [tabindex]:not([tabindex="-1"])')]
      if (!focusable.length) {
        event.preventDefault()
        dialog.focus()
        return
      }

      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey && (document.activeElement === first || document.activeElement === dialog)) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('keydown', handleKeyDown)
      previousFocus?.focus?.()
    }
  }, [])

  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section ref={dialogRef} className={`modal ${size}`} role="dialog" aria-modal="true" aria-labelledby="modal-title" tabIndex="-1">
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

export function LoadingState({ label = 'Loading data…' }) {
  return <div className="page-loading" role="status">{label}</div>
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="inline-notice error" role="alert">
      <AlertTriangle size={16} />
      <span>{message}</span>
      {onRetry && <button className="button secondary compact" onClick={onRetry}><RefreshCw size={14} /> Retry</button>}
    </div>
  )
}
