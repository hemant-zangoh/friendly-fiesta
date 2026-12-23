import type { ShellNavItem } from './shell/RecruiterShell'

export {
  DASHBOARD_FIXTURE,
  RecruiterDashboardPage,
} from './dashboard/DashboardPage'
export type {
  DashboardDataState,
  DashboardMetric,
  DashboardMetricAccent,
  DashboardRecentAssessment,
  DashboardViewData,
  RecruiterDashboardPageProps,
} from './dashboard/DashboardPage'

export const DASHBOARD_NAV_ITEMS: ShellNavItem[] = [
  { id: 'dashboard', label: 'Dashboard', roles: ['recruiter'] },
  { id: 'candidates', label: 'Candidates', roles: ['recruiter'] },
  { id: 'reviews', label: 'Reviews', roles: ['recruiter'] },
]
