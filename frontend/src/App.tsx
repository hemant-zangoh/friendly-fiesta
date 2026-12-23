import { useEffect } from 'react'
import { RecruiterShell } from './features/recruiter/shell/RecruiterShell'
import { applyDocumentLocale, resolveLocale } from './shared/i18n'
import {
  DASHBOARD_NAV_ITEMS,
  RecruiterDashboardPage,
} from './features/recruiter/RecruiterPages'

/** Configured branding placeholder; real branding lands with a later ticket. */
const BRAND_NAME = 'Interview OS'
const LOCALE = resolveLocale()

export default function App() {
  useEffect(() => {
    applyDocumentLocale(LOCALE)
  }, [])

  return (
    <RecruiterShell
      locale={LOCALE}
      role="recruiter"
      brandName={BRAND_NAME}
      activeItemId="dashboard"
      navItems={DASHBOARD_NAV_ITEMS}
    >
      <RecruiterDashboardPage />
    </RecruiterShell>
  )
}
