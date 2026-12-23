import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'

import { RecruiterShell } from '../../features/recruiter/shell/RecruiterShell'
import type { ShellNavItem } from '../../features/recruiter/shell/RecruiterShell'
import {
  applyDocumentLocale,
  defaultLocale,
  getDocumentLocale,
  interpolate,
  resolveLocale,
  translate,
  type Locale,
} from './index'

const navItems: ShellNavItem[] = [
  { id: 'dashboard', label: 'Dashboard', roles: ['recruiter'] },
  { id: 'candidates', label: 'Candidates', roles: ['recruiter'] },
]

function renderShell(locale?: Locale) {
  render(
    <RecruiterShell
      role="recruiter"
      brandName="Interview OS"
      activeItemId="dashboard"
      navItems={navItems}
      locale={locale}
    >
      <p>Dashboard content</p>
    </RecruiterShell>,
  )
}

afterEach(() => {
  document.documentElement.lang = 'en'
  document.documentElement.removeAttribute('dir')
})

describe('locale catalog', () => {
  it('falls back to the English default for unsupported locales', () => {
    expect(defaultLocale).toBe('en')
    expect(resolveLocale()).toBe('en')
    expect(resolveLocale('hi')).toBe('hi')
    expect(resolveLocale('fr')).toBe('en')
  })

  it('preserves English shell labels and interpolates named values', () => {
    expect(translate('en', 'role.recruiter')).toBe('recruiter')
    expect(translate('en', 'navigation.primary')).toBe('Primary')
    expect(interpolate('Welcome, {name}', { name: 'Recruiter' })).toBe(
      'Welcome, Recruiter',
    )
  })

  it('resolves Hindi messages and left-to-right document output', () => {
    expect(translate('hi', 'role.recruiter')).toBe('भर्तीकर्ता')
    expect(translate('hi', 'navigation.primary')).toBe('मुख्य')
    expect(getDocumentLocale('hi')).toEqual({ lang: 'hi', dir: 'ltr' })
    expect(getDocumentLocale('fr')).toEqual({ lang: 'en', dir: 'ltr' })
  })

  it('applies the resolved locale to a document element', () => {
    expect(applyDocumentLocale('fr')).toEqual({ lang: 'en', dir: 'ltr' })
    expect(document.documentElement.lang).toBe('en')
    expect(document.documentElement.dir).toBe('ltr')
  })

  it('renders unchanged English shell labels and navigation order', () => {
    renderShell()

    expect(screen.getByRole('banner')).toHaveTextContent('recruiter')
    expect(screen.getByRole('navigation', { name: 'Primary' })).toBeInTheDocument()
    expect(
      screen.getAllByRole('link').map((link) => link.textContent),
    ).toEqual(['Dashboard', 'Candidates'])
  })

  it('renders translated Hindi shell labels and preserves keyboard navigation', async () => {
    const user = userEvent.setup()
    renderShell('hi')

    expect(screen.getByRole('banner')).toHaveTextContent('भर्तीकर्ता')
    expect(
      screen.getByRole('navigation', { name: 'मुख्य' }),
    ).toBeInTheDocument()
    expect(
      screen.getAllByRole('link').map((link) => link.textContent),
    ).toEqual(['Dashboard', 'Candidates'])

    await user.tab()
    expect(screen.getAllByRole('link')[0]).toHaveFocus()
  })
})
