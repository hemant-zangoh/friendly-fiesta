import { useEffect, useState } from 'react'
import {
  api,
  ApiRequestError,
  type ReadinessReadyStatus,
} from '../../../shared/api'
import { Button, Card, ErrorState, LoadingState } from '../../../shared/ui'
import { CandidateLayout } from '../CandidatePages'
import {
  ClosedAssessmentCard,
  UnavailableLinkCard,
} from '../CandidateModals'

/**
 * Candidate readiness (CAST-25). Stacks consent, the device/environment
 * check, and the non-scored practice sample above the gated Start action.
 * Readiness state is persisted per invitation, so a refresh resumes where
 * the candidate left off. The Start action authorizes only: connecting it
 * to the scored attempt (CAST-39) lands with CAST-55, and this page never
 * creates a local attempt.
 *
 * The device check inspects the environment without recording anything:
 * it never calls getUserMedia, so no camera or mic is accessed here.
 */
export interface ReadinessPageProps {
  invitationId: string
}

type ReadinessState =
  | { kind: 'loading' }
  | { kind: 'ready'; status: ReadinessReadyStatus }
  | { kind: 'closed'; closedAt: string | null }
  | { kind: 'unavailable' }
  | { kind: 'error'; message: string }

const CONSENT_REVISION = 1

/** Environment probe only; returns false when the browser cannot host a check. */
function runEnvironmentCheck(): boolean {
  if (!window.isSecureContext) {
    return false
  }
  return Boolean(
    navigator.mediaDevices &&
      typeof navigator.mediaDevices.enumerateDevices === 'function',
  )
}

export function ReadinessPage({ invitationId }: ReadinessPageProps) {
  const [state, setState] = useState<ReadinessState>({ kind: 'loading' })
  const [feedback, setFeedback] = useState<string | null>(null)
  const [feedbackError, setFeedbackError] = useState(false)
  const [busy, setBusy] = useState(false)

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
        if (
          error instanceof ApiRequestError &&
          (error.status === 403 || error.status === 404 || error.status === 410)
        ) {
          setState({ kind: 'unavailable' })
          return
        }
        setState({ kind: 'error', message: 'We could not load your readiness.' })
      })
    return () => {
      cancelled = true
    }
  }, [invitationId])

  if (state.kind !== 'ready') {
    if (state.kind === 'loading') {
      return (
        <LoadingState
          title="Checking your readiness"
          description="One moment while we load your readiness checks."
        />
      )
    }
    if (state.kind === 'closed') {
      return <ClosedAssessmentCard closedAt={state.closedAt} />
    }
    if (state.kind === 'unavailable') {
      return <UnavailableLinkCard />
    }
    return (
      <ErrorState
        title={state.message}
        description="The connection to the server failed. Your progress is safe."
        action={
          <Button onClick={() => window.location.reload()}>Reload</Button>
        }
      />
    )
  }

  const status = state.status
  const canStart =
    status.consent.state === 'given' && status.device_check.state === 'passed'

  async function run(action: () => Promise<ReadinessReadyStatus>) {
    setBusy(true)
    setFeedback(null)
    setFeedbackError(false)
    try {
      setState({ kind: 'ready', status: await action() })
    } catch (error: unknown) {
      setFeedbackError(true)
      setFeedback(
        error instanceof ApiRequestError && error.status === 410
          ? 'This invitation is no longer available.'
          : 'That action could not be saved. Please retry.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <CandidateLayout>
      <h1>Assessment readiness</h1>
      <p aria-live="polite" className={feedbackError ? 'cast-readiness__feedback cast-readiness__feedback--error' : 'cast-readiness__feedback'}>
        {feedback ?? 'Complete each check below. Start unlocks when consent and the device check pass.'}
      </p>

      <Card title="Consent">
        {status.consent.state === 'given' ? (
          <p>Consent recorded. Thank you.</p>
        ) : (
          <>
            <p>
                I agree to the assessment rules, the integrity policy, and the
                processing of my responses for this hiring process.
            </p>
            <div className="cast-readiness__card-actions">
              <Button
                disabled={busy}
                onClick={() =>
                  void run(() => api.recordConsent(invitationId, CONSENT_REVISION))
                }
              >
                Give consent
              </Button>
            </div>
          </>
        )}
      </Card>

      <Card title="Device check">
        {status.device_check.state === 'passed' ? (
          <p>Environment verified. Nothing was recorded.</p>
        ) : (
          <>
            <p>
              We verify your browser can host the assessment. No camera or
              microphone is accessed during this check.
            </p>
            {status.device_check.state === 'failed' ? (
              <p className="cast-readiness__feedback cast-readiness__feedback--error">
                The last check failed. Retry, or contact your hiring team if it
                keeps failing.
              </p>
            ) : null}
            <div className="cast-readiness__card-actions">
              <Button
                disabled={busy}
                onClick={() =>
                  void run(() =>
                    api.recordDeviceCheck(invitationId, runEnvironmentCheck()),
                  )
                }
              >
                {status.device_check.state === 'failed'
                  ? 'Retry device check'
                  : 'Run device check'}
              </Button>
            </div>
          </>
        )}
      </Card>

      <Card title="Practice sample (not scored)">
        <p>
          Try one sample question to get used to the workspace. Practice is
          never scored and does not affect your result.
        </p>
        {status.practice.state === 'completed' ? (
          <p>Practice completed.</p>
        ) : (
          <div className="cast-readiness__card-actions">
            <Button
              disabled={busy}
              onClick={() => void run(() => api.completePractice(invitationId))}
            >
              Complete practice sample
            </Button>
          </div>
        )}
      </Card>

      <Card title="Start">
        <p>
          {canStart
            ? 'All required checks passed. Start opens your assessment session.'
            : 'Start unlocks after consent and a passing device check.'}
        </p>
        {status.start_authorized ? (
          <p role="status">
            You are authorized to start. The assessment session connects in a
            later step, so no attempt has been created yet.
          </p>
        ) : (
          <div className="cast-readiness__card-actions">
            <Button
              disabled={!canStart || busy}
              onClick={() => void run(() => api.authorizeStart(invitationId))}
            >
              Start assessment
            </Button>
          </div>
        )}
      </Card>
    </CandidateLayout>
  )
}
