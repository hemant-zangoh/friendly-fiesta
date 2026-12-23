import { RecruiterShell } from './features/recruiter/shell/RecruiterShell'
import {
  DASHBOARD_NAV_ITEMS,
  RecruiterDashboardPage,
} from './features/recruiter/RecruiterPages'

/** Configured branding placeholder; real branding lands with a later ticket. */
const BRAND_NAME = 'Interview OS'

export default function App() {
  return (
    <RecruiterShell
      role="recruiter"
      brandName={BRAND_NAME}
      activeItemId="dashboard"
      navItems={DASHBOARD_NAV_ITEMS}
    >
      <RecruiterDashboardPage />
    </RecruiterShell>
  )
}
