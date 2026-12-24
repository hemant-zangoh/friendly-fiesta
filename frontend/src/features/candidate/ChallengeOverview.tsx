import { useCallback, useEffect, useState } from 'react'
import { api, ApiRequestError, type QuestionsSet } from '../../shared/api'
import { Button, ErrorState, LoadingState } from '../../shared/ui'
import { navigateTo } from '../auth/AuthPages'
import { CandidateHeader } from './CandidatePages'
import { UnavailableLinkCard } from './CandidateModals'
import './questions/questions.css'

/**
 * Candidate challenge overview (CAST-26). Renders the challenge brief and
 * context from the released snapshot supplied by the typed API, with a
 * bottom start bar into the question list. Geometry is prompt-based: the
 * PNG exports and visual audit were not supplied with this task, so pixel
 * reconciliation stays pending in line with the CAST-30 token precedent.
 */
export interface ChallengeOverviewProps {
  sessionId: string
}

type OverviewState =
  | { kind: 'loading' }
  | { kind: 'ready'; set: QuestionsSet }
  | { kind: 'unavailable' }
  | { kind: 'error'; message: string }

export function ChallengeOverview({ sessionId }: ChallengeOverviewProps) {
  const [state, setState] = useState<OverviewState>({ kind: 'loading' })

  const load = useCallback(() => {
    setState({ kind: 'loading' })
    let cancelled = false
    api
      .questionsSet(sessionId)
      .then((set) => {
        if (!cancelled) {
          setState({ kind: 'ready', set })
        }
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
        setState({
          kind: 'error',
          message: 'The challenge brief could not be loaded.',
        })
      })
    return () => {
      cancelled = true
    }
  }, [sessionId])

  useEffect(() => load(), [load])

  if (state.kind === 'unavailable') {
    return <UnavailableLinkCard />
  }

  return (
    <div className="cast-candidate-flow">
      <CandidateHeader />
      <main className="cast-overview__layout">
        {state.kind === 'loading' && (
          <LoadingState
            title="Loading the challenge"
            description="One moment while the released challenge loads."
          />
        )}
        {state.kind === 'error' && (
          <ErrorState
            title="Challenge unavailable"
            description={state.message}
            action={<Button onClick={load}>Retry</Button>}
          />
        )}
        {state.kind === 'ready' && (
          <>
            <section
              className="cast-overview__brief"
              aria-labelledby="cast-overview-title"
            >
              <h1 id="cast-overview-title">{state.set.title}</h1>
              <p>{state.set.description || 'No brief was published for this challenge.'}</p>
            </section>
            <aside className="cast-overview__context" aria-label="Challenge context">
              <dl>
                <div>
                  <dt>Duration</dt>
                  <dd>
                    {state.set.duration_minutes === null
                      ? 'Not limited'
                      : `${state.set.duration_minutes} minutes`}
                  </dd>
                </div>
                <div>
                  <dt>Questions</dt>
                  <dd>{state.set.progress.total}</dd>
                </div>
                <div>
                  <dt>Status</dt>
                  <dd>{state.set.submitted ? 'Submitted' : 'Ready to start'}</dd>
                </div>
              </dl>
            </aside>
            <div className="cast-overview__start">
              <Button
                onClick={() =>
                  navigateTo(
                    `/questions?session=${encodeURIComponent(sessionId)}`,
                  )
                }
              >
                Start assessment
              </Button>
            </div>
          </>
        )}
      </main>
    </div>
  )
}
