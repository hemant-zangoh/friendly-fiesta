import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import {
  DASHBOARD_FIXTURE,
  RecruiterDashboardPage,
} from './DashboardPage'

describe('RecruiterDashboardPage', () => {
  it('renders the named dashboard fixture and recent assessments', () => {
    render(<RecruiterDashboardPage />)

    expect(screen.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
    expect(
      DASHBOARD_FIXTURE.metrics.map((metric) => metric.label),
    ).toEqual([
      'Active assessments',
      'Awaiting review',
      'Completed this week',
      'Invitations pending',
    ])
    for (const metric of DASHBOARD_FIXTURE.metrics) {
      expect(screen.getByText(metric.label)).toBeVisible()
      expect(screen.getByText(String(metric.value))).toBeVisible()
    }
    expect(screen.getByText('Example Candidate A')).toBeVisible()
    expect(screen.getByText('Frontend fundamentals')).toBeVisible()
    expect(screen.getByText('In review')).toBeVisible()
    expect(screen.getByText('2026-12-21')).toBeVisible()
  })

  it('opens the review queue from the dashboard CTA', async () => {
    const user = userEvent.setup()
    render(<RecruiterDashboardPage />)

    await user.click(
      screen.getByRole('button', { name: 'Review submissions' }),
    )

    expect(
      screen.getByRole('dialog', { name: 'Review queue' }),
    ).toHaveAttribute('aria-modal', 'true')
  })

  it('keeps loading, empty, and error states explicit', () => {
    const { rerender } = render(<RecruiterDashboardPage dataState="loading" />)
    expect(screen.getByRole('status')).toHaveTextContent(
      'Loading recent assessments',
    )

    rerender(<RecruiterDashboardPage dataState="empty" />)
    expect(screen.getByText('No recent assessments')).toBeVisible()
    expect(
      screen.getByRole('button', { name: 'Review submissions' }),
    ).toBeEnabled()

    rerender(<RecruiterDashboardPage dataState="error" />)
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Recent assessments are unavailable',
    )
  })
})
