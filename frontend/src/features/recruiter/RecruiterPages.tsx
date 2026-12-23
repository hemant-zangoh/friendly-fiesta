import { useState } from 'react'
import {
  Button,
  Card,
  Dialog,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../shared/ui'
import type { ShellNavItem } from './shell/RecruiterShell'

/**
 * Named screenshot/test fixtures only, per the CAST-30 brief. These values
 * are design examples, not product data: dashboard metrics bind to the
 * summary endpoint and recent assessments to the scoped API in later
 * tickets.
 */
export const DASHBOARD_FIXTURE = {
  metrics: [
    { id: 'active', label: 'Active assessments', value: '12' },
    { id: 'awaiting-review', label: 'Awaiting review', value: '5' },
    { id: 'completed', label: 'Completed this week', value: '23' },
    { id: 'invited', label: 'Invitations pending', value: '8' },
  ],
  recent: [
    {
      id: 'fixture-001',
      candidate: 'Example Candidate A',
      assessment: 'Frontend fundamentals',
      status: 'In review',
      updatedAt: '2026-12-21',
    },
    {
      id: 'fixture-002',
      candidate: 'Example Candidate B',
      assessment: 'Recruiting operations',
      status: 'Submitted',
      updatedAt: '2026-12-20',
    },
  ],
} as const

export const DASHBOARD_NAV_ITEMS: ShellNavItem[] = [
  { id: 'dashboard', label: 'Dashboard', roles: ['recruiter'] },
  { id: 'candidates', label: 'Candidates', roles: ['recruiter'] },
  { id: 'reviews', label: 'Reviews', roles: ['recruiter'] },
]

export type DashboardDataState = 'ready' | 'loading' | 'empty' | 'error'

export interface RecruiterDashboardPageProps {
  dataState?: DashboardDataState
}

/** Placeholder layout only; page styling is finalized with feature tickets. */
const layoutStyles = {
  metrics: {
    display: 'grid',
    gap: 'var(--cast-space-4)',
    gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
    margin: 'var(--cast-space-4) 0',
  },
  metricValue: {
    margin: 0,
    fontSize: 'var(--cast-text-2xl)',
    fontWeight: 700,
  },
  recentList: {
    margin: '0 0 var(--cast-space-4)',
    padding: 0,
    listStyle: 'none',
    display: 'grid',
    gap: 'var(--cast-space-2)',
  },
  recentRow: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
    gap: 'var(--cast-space-2)',
    padding: 'var(--cast-space-2) 0',
    borderBottom: '1px solid var(--cast-border)',
  },
} as const

export function RecruiterDashboardPage({
  dataState = 'ready',
}: RecruiterDashboardPageProps) {
  const [reviewOpen, setReviewOpen] = useState(false)

  return (
    <div className="recruiter-dashboard">
      <h1 className="recruiter-dashboard__heading">Dashboard</h1>
      <div style={layoutStyles.metrics}>
        {DASHBOARD_FIXTURE.metrics.map((metric) => (
          <Card key={metric.id} title={metric.label} className="recruiter-dashboard__metric">
            <p style={layoutStyles.metricValue}>{metric.value}</p>
          </Card>
        ))}
      </div>
      {dataState === 'loading' ? (
        <LoadingState
          title="Loading recent assessments"
          description="Fetching the latest activity for your team."
        />
      ) : null}
      {dataState === 'empty' ? (
        <EmptyState
          title="No recent assessments"
          description="Released assessments and their status will appear here."
        />
      ) : null}
      {dataState === 'error' ? (
        <ErrorState
          title="Recent assessments are unavailable"
          description="We could not load activity right now. Try again shortly."
        />
      ) : null}
      {dataState === 'ready' ? (
        <Card title="Recent assessments">
          <ul style={layoutStyles.recentList}>
            {DASHBOARD_FIXTURE.recent.map((item) => (
              <li key={item.id} style={layoutStyles.recentRow}>
                <span>
                  {item.candidate}
                </span>
                <span>{item.assessment}</span>
                <span>{item.status}</span>
                <span>{item.updatedAt}</span>
              </li>
            ))}
          </ul>
          <Button onClick={() => setReviewOpen(true)}>Review submissions</Button>
        </Card>
      ) : null}
      <Dialog
        open={reviewOpen}
        title="Review queue"
        onDismiss={() => setReviewOpen(false)}
        footer={
          <Button variant="secondary" onClick={() => setReviewOpen(false)}>
            Close
          </Button>
        }
      >
        <p>
          Review actions land with the assessment review ticket. This dialog
          demonstrates the shared accessible dialog primitive.
        </p>
      </Dialog>
    </div>
  )
}
