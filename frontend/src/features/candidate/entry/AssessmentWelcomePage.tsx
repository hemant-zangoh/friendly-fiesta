import { useEffect, useState } from 'react'
import {
  api,
  ApiRequestError,
  type ReadinessReadyStatus,
} from '../../../shared/api'
import { Button, ErrorState, LoadingState } from '../../../shared/ui'
import { navigateTo } from '../../auth/AuthPages'
import {
  AssessmentSummary,
  CandidateLayout,
  PreparationRules,
} from '../CandidatePages'
import {
  ClosedAssessmentCard,
  UnavailableLinkCard,
} from '../CandidateModals'

/**
 * Candidate assessment welcome (CAST-25). Populates the intro, section
 * summary, duration, and rules from the invite's released assessment and
 * routes into readiness. Invalid, revoked, or unaccepted invitations and
 * closed assessments resolve to their status cards; nothing here starts an
 * attempt or a clock.
 */
export interface AssessmentWelcomePageProps {
  invitationId: string
}

type WelcomeState =
  | { kind: 'loading' }
  | { kind: 'ready'; status: ReadinessReadyStatus }
  | { kind: 'closed'; closedAt: string | null }
  | { kind: 'unavailable' }
  | { kind: 'signInRequired' }
  | { kind: 'error'; message: string }

export function AssessmentWelcomePage({
  invitationId,
}: AssessmentWelcomePageProps) {
  const [state, setState] = useState<WelcomeState>({ kind: 'loading' })
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let cancelled = false
    setState({ kind: 'loading' })
    api
      .readinessStatus(invitationId)
      .then((status) => {
        if (cancelled) {
          return
        }
        if (status.outcome === 'closed') {
          setState({ kind: 'closed', closedAt: status.closed_at })
          return
        }
        setState({ kind: 'ready', status })
      })
      .catch((error: unknown) => {
        if (cancelled) {
          return
        }
        if (error instanceof ApiRequestError) {
          if (error.status === 401) {
            setState({ kind: 'signInRequired' })
            return
          }
          if (error.status === 403 || error.status === 404 || error.status === 410) {
            setState({ kind: 'unavailable' })
            return
          }
        }
        setState({ kind: 'error', message: 'We could not load this invitation.' })
      })
    return () => {
      cancelled = true
    }
  }, [invitationId, reloadKey])

  if (state.kind === 'loading') {
    return (
      <LoadingState
        title="Loading your invitation"
        description="One moment while we check this assessment link."
      />
    )
  }

  if (state.kind === 'closed') {
    return <ClosedAssessmentCard closedAt={state.closedAt} />
  }

  if (state.kind === 'unavailable') {
    return <UnavailableLinkCard />
  }

  if (state.kind === 'signInRequired') {
    return (
      <ErrorState
        title="Sign in to continue"
        description="Sign in with the invited account, then open this link again."
        action={
          <Button onClick={() => navigateTo('/sign-in')}>Go to sign in</Button>
        }
      />
    )
  }

  if (state.kind === 'error') {
    return (
      <ErrorState
        title={state.message}
        description="The connection to the server failed. Your progress is safe."
        action={
          <Button onClick={() => setReloadKey((key) => key + 1)}>
            Retry
          </Button>
        }
      />
    )
  }

  return (
    <CandidateLayout>
      <section aria-labelledby="cast-candidate-welcome">
        <h1 id="cast-candidate-welcome">Welcome to your assessment</h1>
        <p>
          Review the summary below, complete the readiness checks, and start
          when you are ready. The scored attempt begins only after the
          readiness gate passes.
        </p>
      </section>
      <AssessmentSummary
        title={state.status.title}
        durationMinutes={state.status.duration_minutes}
        questionCount={state.status.question_count}
      />
      <PreparationRules />
      <Button
        onClick={() =>
          navigateTo(
            `/readiness?invitation=${encodeURIComponent(invitationId)}`,
          )
        }
      >
        Continue to readiness
      </Button>
    </CandidateLayout>
  )
}
