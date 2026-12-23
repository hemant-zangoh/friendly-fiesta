import { useEffect, useId, useRef } from 'react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import './ui.css'

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ')

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary'
}

export function Button({
  variant = 'primary',
  className = '',
  type = 'button',
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`cast-button cast-button--${variant} ${className}`.trim()}
      {...rest}
    />
  )
}

export interface CardProps {
  title?: string
  className?: string
  children: ReactNode
}

export function Card({ title, className = '', children }: CardProps) {
  return (
    <section className={`cast-card ${className}`.trim()} aria-label={title}>
      {title ? <h2 className="cast-card__title">{title}</h2> : null}
      <div className="cast-card__body">{children}</div>
    </section>
  )
}

export interface StateProps {
  title: string
  description?: string
  action?: ReactNode
}

export function LoadingState({ title, description }: StateProps) {
  return (
    <div className="cast-state" role="status" aria-live="polite">
      <p className="cast-state__title">{title}</p>
      {description ? (
        <p className="cast-state__description">{description}</p>
      ) : null}
    </div>
  )
}

export function EmptyState({ title, description, action }: StateProps) {
  return (
    <div className="cast-state cast-state--empty">
      <p className="cast-state__title">{title}</p>
      {description ? (
        <p className="cast-state__description">{description}</p>
      ) : null}
      {action}
    </div>
  )
}

export function ErrorState({ title, description, action }: StateProps) {
  return (
    <div className="cast-state cast-state--error" role="alert">
      <p className="cast-state__title">{title}</p>
      {description ? (
        <p className="cast-state__description">{description}</p>
      ) : null}
      {action}
    </div>
  )
}

export interface DialogProps {
  open: boolean
  title: string
  onDismiss: () => void
  children: ReactNode
  footer?: ReactNode
}

export function Dialog({ open, title, onDismiss, children, footer }: DialogProps) {
  const panelRef = useRef<HTMLDivElement>(null)
  const titleId = useId()
  const restoreFocusRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!open) {
      return
    }
    restoreFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null
    const panel = panelRef.current
    const initialFocus = panel?.querySelector<HTMLElement>(FOCUSABLE_SELECTOR) ?? panel
    initialFocus?.focus()

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault()
        onDismiss()
        return
      }
      if (event.key !== 'Tab' || !panelRef.current) {
        return
      }
      const focusables = Array.from(
        panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
      )
      if (focusables.length === 0) {
        event.preventDefault()
        panelRef.current.focus()
        return
      }
      const first = focusables[0]
      const last = focusables[focusables.length - 1]
      const active = document.activeElement
      if (event.shiftKey && (active === first || active === panelRef.current)) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && active === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener('keydown', handleKeyDown, true)
    return () => {
      document.removeEventListener('keydown', handleKeyDown, true)
      restoreFocusRef.current?.focus()
    }
  }, [open, onDismiss])

  if (!open) {
    return null
  }

  return (
    <div className="cast-dialog-overlay">
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className="cast-dialog"
      >
        <h2 id={titleId} className="cast-dialog__title">
          {title}
        </h2>
        <div className="cast-dialog__body">{children}</div>
        {footer ? <div className="cast-dialog__footer">{footer}</div> : null}
      </div>
    </div>
  )
}
