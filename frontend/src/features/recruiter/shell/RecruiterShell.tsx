import type { ReactNode } from 'react'
import './shell.css'

export interface ShellNavItem {
  id: string
  label: string
  /** Roles allowed to see this navigation entry. */
  roles: readonly string[]
}

export interface RecruiterShellProps {
  role: string
  brandName: string
  activeItemId: string
  navItems: ShellNavItem[]
  children: ReactNode
}

export function RecruiterShell({
  role,
  brandName,
  activeItemId,
  navItems,
  children,
}: RecruiterShellProps) {
  const visibleItems = navItems.filter((item) => item.roles.includes(role))

  return (
    <div className="cast-shell">
      <header className="cast-shell__header">
        <span className="cast-shell__brand">{brandName}</span>
        <span className="cast-shell__role">{role}</span>
      </header>
      <nav className="cast-shell__nav" aria-label="Primary">
        <ul className="cast-shell__nav-list">
          {visibleItems.map((item) => {
            const active = item.id === activeItemId
            return (
              <li key={item.id}>
                <a
                  href={`#${item.id}`}
                  className="cast-shell__nav-link"
                  aria-current={active ? 'page' : undefined}
                >
                  {item.label}
                </a>
              </li>
            )
          })}
        </ul>
      </nav>
      <main className="cast-shell__content">{children}</main>
    </div>
  )
}
