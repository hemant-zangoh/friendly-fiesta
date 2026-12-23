import { useState } from 'react'
import {
  Button,
  Card,
  Dialog,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../../shared/ui'
import './dashboard.css'

export type DashboardMetricAccent =
  | 'active'
  | 'review'
  | 'completed'
  | 'invited'

export interface DashboardMetric {
  id: string
  label: string
  value: string | number
  accent?: DashboardMetricAccent
}

export interface DashboardRecentAssessment {
  id: string
  candidate: string
  assessment: string
  status: string
  updatedAt: string
}

export interface DashboardViewData {
  metrics: readonly DashboardMetric[]
  recent: readonly DashboardRecentAssessment[]
}

export const DASHBOARD_FIXTURE: DashboardViewData = {
  metrics: [
    {
      id: 'active',
      label: 'Active assessments',
      value: '12',
      accent: 'active',
    },
    {
      id: 'awaiting-review',
      label: 'Awaiting review',
      value: '5',
      accent: 'review',
    },
    {
      id: 'completed',
      label: 'Completed this week',
      value: '23',
      accent: 'completed',
    },
    {
      id: 'invited',
      label: 'Invitations pending',
      value: '8',
      accent: 'invited',
    },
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
}

export type DashboardDataState = 'ready' | 'loading' | 'empty' | 'error'

export interface RecruiterDashboardPageProps {
  dataState?: DashboardDataState
  data?: DashboardViewData
}

export function RecruiterDashboardPage({
  dataState = 'ready',
  data = DASHBOARD_FIXTURE,
}: RecruiterDashboardPageProps) {
  const [reviewOpen, setReviewOpen] = useState(false)

  return (
    <div className="recruiter-dashboard">
      <h1 className="recruiter-dashboard__heading">Dashboard</h1>
      <div className="recruiter-dashboard__metrics">
        {data.metrics.map((metric) => (
          <Card
            key={metric.id}
            title={metric.label}
            className={`recruiter-dashboard__metric${
              metric.accent
                ? ` recruiter-dashboard__metric--${metric.accent}`
                : ''
            }`}
          >
            <p className="recruiter-dashboard__metric-value">{metric.value}</p>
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
          action={
            <Button onClick={() => setReviewOpen(true)}>
              Review submissions
            </Button>
          }
        />
      ) : null}
      {dataState === 'error' ? (
        <ErrorState
          title="Recent assessments are unavailable"
          description="We could not load activity right now. Try again shortly."
        />
      ) : null}
      {dataState === 'ready' ? (
        <Card
          title="Recent assessments"
          className="recruiter-dashboard__recent"
        >
          <ul className="recruiter-dashboard__recent-list">
            {data.recent.map((item) => (
              <li
                key={item.id}
                className="recruiter-dashboard__recent-item"
              >
                <span>{item.candidate}</span>
                <span>{item.assessment}</span>
                <span>{item.status}</span>
                <span>{item.updatedAt}</span>
              </li>
            ))}
          </ul>
          <div className="recruiter-dashboard__recent-actions">
            <Button onClick={() => setReviewOpen(true)}>
              Review submissions
            </Button>
          </div>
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
