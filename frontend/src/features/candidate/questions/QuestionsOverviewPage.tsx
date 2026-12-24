import { useCallback, useEffect, useRef, useState } from 'react'
import {
  api,
  ApiRequestError,
  type QuestionsSet,
} from '../../../shared/api'
import {
  Button,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../../shared/ui'
import { CandidateHeader } from '../CandidatePages'
import { UnavailableLinkCard } from '../CandidateModals'
import './questions.css'

const AUTOSAVE_DELAY_MS = 800
const MAX_ANSWER_LENGTH = 10000

interface LocalDraft {
  kind: 'written' | 'choice'
  value: string
  revision: number
  dirty: boolean
}

type LoadState =
  | { kind: 'loading' }
  | { kind: 'ready'; set: QuestionsSet }
  | { kind: 'unavailable' }
  | { kind: 'error'; message: string }

type SaveState = 'idle' | 'saving' | 'saved' | 'error'

function formatClock(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${minutes}:${String(seconds).padStart(2, '0')}`
}

/**
 * Candidate question list and written-answer experience (CAST-26).
 *
 * Renders the pinned released question set for one attempt session:
 * ordered navigation, written and choice answers, progress, and a
 * server-time countdown. Drafts autosave against the optimistic
 * per-question revision; a stale 409 reconciles against the server copy
 * and never discards newer local typing. A response older than the
 * applied revision is dropped, so a late response cannot overwrite a
 * newer edit. Submission lands with CAST-55 and is not started here.
 *
 * Geometry is prompt-based: the PNG exports and visual audit were not
 * supplied with this task, so pixel reconciliation stays pending in
 * line with the CAST-30 token precedent.
 */
export interface QuestionsOverviewPageProps {
  sessionId: string
}

export function QuestionsOverviewPage({
  sessionId,
}: QuestionsOverviewPageProps) {
  const [load, setLoad] = useState<LoadState>({ kind: 'loading' })
  const [drafts, setDrafts] = useState<Record<string, LocalDraft>>({})
  const [activeId, setActiveId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [saveState, setSaveState] = useState<SaveState>('idle')
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(
    null,
  )

  const setRef = useRef<QuestionsSet | null>(null)
  const draftsRef = useRef(drafts)
  const activeIdRef = useRef(activeId)
  const appliedRevisions = useRef<Record<string, number>>({})
  const saveTimer = useRef<number | null>(null)

  useEffect(() => {
    draftsRef.current = drafts
  }, [drafts])

  useEffect(() => {
    activeIdRef.current = activeId
  }, [activeId])

  useEffect(() => {
    setRef.current = load.kind === 'ready' ? load.set : null
  }, [load])

  useEffect(
    () => () => {
      if (saveTimer.current !== null) {
        window.clearTimeout(saveTimer.current)
      }
    },
    [],
  )

  const loadSet = useCallback(async () => {
    setLoad({ kind: 'loading' })
    try {
      const set = await api.questionsSet(sessionId)
      setLoad({ kind: 'ready', set })
      setDrafts((previous) => {
        const merged: Record<string, LocalDraft> = {}
        for (const question of set.questions) {
          const local = previous[question.id]
          const server = question.draft
          const serverDraft: LocalDraft = server
            ? {
                kind: server.kind,
                value:
                  server.kind === 'written'
                    ? (server.text ?? '')
                    : (server.choice_id ?? ''),
                revision: server.revision,
                dirty: false,
              }
            : {
                kind: question.answer_kind,
                value: '',
                revision: 0,
                dirty: false,
              }
          merged[question.id] = local?.dirty
            ? { ...local, revision: serverDraft.revision }
            : serverDraft
        }
        return merged
      })
      setActiveId((current) =>
        current && set.questions.some((question) => question.id === current)
          ? current
          : (set.questions[0]?.id ?? null),
      )
    } catch (error: unknown) {
      if (
        error instanceof ApiRequestError &&
        (error.status === 403 || error.status === 404 || error.status === 410)
      ) {
        setLoad({ kind: 'unavailable' })
        return
      }
      setLoad({
        kind: 'error',
        message: 'The question list could not be loaded.',
      })
    }
  }, [sessionId])

  useEffect(() => {
    void loadSet()
  }, [loadSet])

  useEffect(() => {
    if (load.kind !== 'ready' || !load.set.deadline) {
      setRemainingSeconds(null)
      return
    }
    const end = Date.parse(load.set.deadline)
    const start = Date.parse(load.set.server_time)
    if (Number.isNaN(end) || Number.isNaN(start)) {
      setRemainingSeconds(null)
      return
    }
    setRemainingSeconds(Math.max(0, Math.round((end - start) / 1000)))
    const timer = window.setInterval(() => {
      setRemainingSeconds((previous) =>
        previous === null ? null : Math.max(0, previous - 1),
      )
    }, 1000)
    return () => window.clearInterval(timer)
  }, [load])

  const saveQuestion = useCallback(
    async (questionId: string | null) => {
      const set = setRef.current
      if (!set || !questionId) {
        return
      }
      const draft = draftsRef.current[questionId]
      if (!draft || !draft.dirty) {
        return
      }
      const body =
        draft.kind === 'written'
          ? {
              revision: draft.revision,
              kind: 'written' as const,
              text: draft.value,
            }
          : {
              revision: draft.revision,
              kind: 'choice' as const,
              choice_id: draft.value,
            }
      setSaveState('saving')
      try {
        const result = await api.updateQuestionAnswer(
          set.session_id,
          questionId,
          body,
        )
        const applied = appliedRevisions.current[questionId] ?? 0
        if (result.draft.revision <= applied) {
          return
        }
        appliedRevisions.current[questionId] = result.draft.revision
        setDrafts((previous) => {
          const current = previous[questionId]
          if (!current || current.revision !== draft.revision) {
            return previous
          }
          return {
            ...previous,
            [questionId]: {
              ...current,
              revision: result.draft.revision,
              dirty: false,
            },
          }
        })
        setSaveState('saved')
      } catch (error: unknown) {
        if (
          error instanceof ApiRequestError &&
          error.code === 'stale_question_draft_revision'
        ) {
          await loadSet()
          setSaveState('idle')
          setNotice(
            'The answer was reconciled with the server copy; your latest typing is kept.',
          )
        } else {
          setSaveState('error')
          setNotice(
            'The answer could not be saved. It stays in the editor; retry after the connection returns.',
          )
        }
      }
    },
    [loadSet],
  )

  const updateDraft = useCallback(
    (questionId: string, patch: Partial<Pick<LocalDraft, 'value'>>) => {
      setDrafts((previous) => {
        const current = previous[questionId]
        if (!current) {
          return previous
        }
        return {
          ...previous,
          [questionId]: { ...current, ...patch, dirty: true },
        }
      })
      if (saveTimer.current !== null) {
        window.clearTimeout(saveTimer.current)
      }
      saveTimer.current = window.setTimeout(() => {
        saveTimer.current = null
        void saveQuestion(questionId)
      }, AUTOSAVE_DELAY_MS)
    },
    [saveQuestion],
  )

  const selectQuestion = useCallback(
    async (questionId: string) => {
      if (saveTimer.current !== null) {
        window.clearTimeout(saveTimer.current)
        saveTimer.current = null
      }
      await saveQuestion(activeIdRef.current)
      setActiveId(questionId)
    },
    [saveQuestion],
  )

  if (load.kind === 'unavailable') {
    return <UnavailableLinkCard />
  }

  const set = load.kind === 'ready' ? load.set : null
  const activeQuestion =
    set?.questions.find((question) => question.id === activeId) ?? null
  const activeDraft = activeQuestion ? drafts[activeQuestion.id] : undefined
  const answeredCount = set
    ? set.questions.filter(
        (question) => (drafts[question.id]?.value ?? '') !== '',
      ).length
    : 0
  const saveLabel =
    saveState === 'saving'
      ? 'Saving…'
      : saveState === 'error'
        ? 'Not saved yet.'
        : activeDraft?.dirty
          ? 'Unsaved changes.'
          : activeDraft && activeDraft.revision > 0
            ? 'Draft saved.'
            : ''

  return (
    <div className="cast-candidate-flow">
      <CandidateHeader />
      <main className="cast-questions__layout">
        {load.kind === 'loading' && (
          <LoadingState
            title="Loading questions"
            description="One moment while the released question list loads."
          />
        )}
        {load.kind === 'error' && (
          <ErrorState
            title="Questions unavailable"
            description={load.message}
            action={<Button onClick={() => void loadSet()}>Retry</Button>}
          />
        )}
        {set && (
          <>
            <section className="cast-questions__main" aria-label="Questions">
              <nav className="cast-questions__nav" aria-label="Question list">
                {set.questions.map((question) => {
                  const answered =
                    (drafts[question.id]?.value ?? '') !== ''
                  return (
                    <button
                      key={question.id}
                      type="button"
                      className="cast-questions__nav-item"
                      aria-current={question.id === activeId}
                      onClick={() => void selectQuestion(question.id)}
                    >
                      <span className="cast-questions__nav-index">
                        {question.position}
                      </span>
                      <span className="cast-questions__nav-prompt">
                        {question.prompt}
                      </span>
                      <span className="cast-questions__nav-state">
                        {answered ? 'Answered' : 'Unanswered'}
                      </span>
                    </button>
                  )
                })}
              </nav>
              {set.questions.length === 0 && (
                <EmptyState
                  title="No questions"
                  description="This released assessment contains no questions."
                />
              )}
              {activeQuestion && activeDraft && (
                <article
                  className="cast-questions__card"
                  aria-labelledby="cast-question-prompt"
                >
                  <p className="cast-questions__meta">
                    Question {activeQuestion.position} of{' '}
                    {set.questions.length} · {activeQuestion.points_max}{' '}
                    points
                    {activeQuestion.requirements
                      ? ` · ${activeQuestion.requirements}`
                      : ''}
                  </p>
                  <h1
                    id="cast-question-prompt"
                    className="cast-questions__prompt"
                  >
                    {activeQuestion.prompt}
                  </h1>
                  {activeQuestion.answer_kind === 'written' ? (
                    <label className="cast-questions__field">
                      <span className="cast-questions__field-label">
                        Written answer
                      </span>
                      <textarea
                        value={activeDraft.value}
                        rows={10}
                        maxLength={MAX_ANSWER_LENGTH}
                        onChange={(event) =>
                          updateDraft(activeQuestion.id, {
                            value: event.target.value,
                          })
                        }
                      />
                      <span className="cast-questions__counter">
                        {activeDraft.value.length} / {MAX_ANSWER_LENGTH}
                      </span>
                    </label>
                  ) : activeQuestion.choices &&
                    activeQuestion.choices.length > 0 ? (
                    <fieldset className="cast-questions__choices">
                      <legend>Choose one option</legend>
                      {activeQuestion.choices.map((choice) => (
                        <label key={choice.id}>
                          <input
                            type="radio"
                            name={activeQuestion.id}
                            value={choice.id}
                            checked={activeDraft.value === choice.id}
                            onChange={() =>
                              updateDraft(activeQuestion.id, {
                                value: choice.id,
                              })
                            }
                          />
                          {choice.label}
                        </label>
                      ))}
                    </fieldset>
                  ) : (
                    <p className="cast-questions__unavailable" role="status">
                      The options for this question are unavailable.
                    </p>
                  )}
                  {saveLabel && (
                    <p className="cast-questions__save" role="status">
                      {saveLabel}
                    </p>
                  )}
                </article>
              )}
              {notice && (
                <p className="cast-questions__notice" role="status">
                  {notice}
                </p>
              )}
            </section>
            <aside
              className="cast-questions__rail"
              aria-label="Assessment progress"
            >
              <div className="cast-questions__timer">
                <p className="cast-questions__rail-label">Time remaining</p>
                <p className="cast-questions__rail-value">
                  {remainingSeconds === null
                    ? '—'
                    : remainingSeconds === 0
                      ? 'Time expired'
                      : formatClock(remainingSeconds)}
                </p>
              </div>
              <div>
                <p className="cast-questions__rail-label">Progress</p>
                <p className="cast-questions__rail-value">
                  {answeredCount} of {set.questions.length} answered
                </p>
              </div>
              {set.submitted && (
                <p className="cast-questions__notice" role="status">
                  This session is submitted.
                </p>
              )}
              <Button disabled>Submit assessment</Button>
              <p className="cast-questions__rail-note">
                Submission opens with the session handoff.
              </p>
            </aside>
          </>
        )}
      </main>
    </div>
  )
}
