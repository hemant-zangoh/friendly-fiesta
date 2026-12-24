import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiRequestError } from '../../../shared/api'
import { Button, Card, ErrorState, LoadingState } from '../../../shared/ui'
import { QuestionBuilder } from './questions/QuestionBuilder'
import './authoring.css'

export type QuestionType =
  | 'short_text'
  | 'long_text'
  | 'numeric'
  | 'multiple_choice'
  | 'rubric'

export const QUESTION_TYPES: readonly { value: QuestionType; label: string }[] = [
  { value: 'short_text', label: 'Short text' },
  { value: 'long_text', label: 'Long text' },
  { value: 'numeric', label: 'Numeric' },
  { value: 'multiple_choice', label: 'Multiple choice' },
  { value: 'rubric', label: 'Rubric-scored' },
]

export interface RubricLevel {
  id: string
  max_points: number
  description: string | null
  position: number
}

export interface RubricCriterion {
  id: string
  label: string
  description: string
  position: number
  levels: RubricLevel[]
}

export interface RubricCriterionInput {
  label: string
  description: string
  levels: { max_points: number; description: string | null }[]
}

export interface AuthoringQuestion {
  id: string
  question_type: QuestionType
  prompt: string
  position: number
  points_max: number
  requirements: string
  ai_policy_enabled: boolean
  rubric: RubricCriterion[]
}

export interface DraftDetails {
  id: string
  organization_id: string
  title: string
  description: string
  duration_minutes: number
  scheduled_at: string | null
  score_threshold: number
  revision: number
  status: 'draft'
  created_at: string
  updated_at: string
  questions: AuthoringQuestion[]
  total_points: number
}

export interface DraftInput {
  title: string
  description: string
  duration_minutes: number
  scheduled_at: string | null
  score_threshold: number
}

interface DraftUpdateInput extends DraftInput {
  revision: number
}

interface QuestionInput {
  question_type: QuestionType
  prompt: string
  points_max: number
  requirements: string
  ai_policy_enabled: boolean
  rubric: RubricCriterionInput[]
}

async function authoringRequest<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/v1/authoring${path}`, {
      method,
      credentials: 'include',
      headers:
        body === undefined
          ? { Accept: 'application/json' }
          : { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiRequestError(0, 'network_error', 'Network request failed.')
  }
  if (!response.ok) {
    let envelope: { code?: string; message?: string } = {}
    try {
      envelope = (await response.json()) as typeof envelope
    } catch {
      // Non-JSON bodies keep the HTTP status and a generic message.
    }
    throw new ApiRequestError(
      response.status,
      envelope.code ?? 'http_error',
      envelope.message ?? 'The request could not be completed.',
    )
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export const authoringApi = {
  createDraft: (organizationId: string, body: DraftInput) =>
    authoringRequest<DraftDetails>(
      'POST',
      `/${organizationId}/drafts`,
      body,
    ),
  getDraft: (organizationId: string, draftId: string) =>
    authoringRequest<DraftDetails>(
      'GET',
      `/${organizationId}/drafts/${draftId}`,
    ),
  updateDraft: (organizationId: string, draftId: string, body: DraftUpdateInput) =>
    authoringRequest<DraftDetails>(
      'PUT',
      `/${organizationId}/drafts/${draftId}`,
      body,
    ),
  createQuestion: (organizationId: string, draftId: string, body: QuestionInput) =>
    authoringRequest<AuthoringQuestion>(
      'POST',
      `/${organizationId}/drafts/${draftId}/questions`,
      body,
    ),
  updateQuestion: (
    organizationId: string,
    draftId: string,
    questionId: string,
    body: Partial<QuestionInput>,
  ) =>
    authoringRequest<AuthoringQuestion>(
      'PUT',
      `/${organizationId}/drafts/${draftId}/questions/${questionId}`,
      body,
    ),
  deleteQuestion: (organizationId: string, draftId: string, questionId: string) =>
    authoringRequest<void>(
      'DELETE',
      `/${organizationId}/drafts/${draftId}/questions/${questionId}`,
    ),
  reorderQuestions: (
    organizationId: string,
    draftId: string,
    questionIds: string[],
  ) =>
    authoringRequest<AuthoringQuestion[]>(
      'PUT',
      `/${organizationId}/drafts/${draftId}/questions/order`,
      { question_ids: questionIds },
    ),
}

export interface CreateAssessmentPageProps {
  organizationId: string
}

type PageStatus = 'composing' | 'loading' | 'ready' | 'error'

export function CreateAssessmentPage({ organizationId }: CreateAssessmentPageProps) {
  const [status, setStatus] = useState<PageStatus>(
    organizationId ? 'composing' : 'error',
  )
  const [draft, setDraft] = useState<DraftDetails | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const loadDraft = useCallback(
    async (current: DraftDetails) => {
      setStatus('loading')
      try {
        setDraft(await authoringApi.getDraft(organizationId, current.id))
        setErrorMessage(null)
        setStatus('ready')
      } catch (error) {
        setErrorMessage(
          error instanceof ApiRequestError
            ? error.message
            : 'The draft could not be loaded.',
        )
        setStatus('error')
      }
    },
    [organizationId],
  )

  const handleCreated = useCallback(
    (created: DraftDetails) => {
      void loadDraft(created)
    },
    [loadDraft],
  )

  const handleQuestionChange = useCallback(() => {
    if (draft) {
      void loadDraft(draft)
    }
  }, [draft, loadDraft])

  if (status === 'loading') {
    return (
      <LoadingState
        title="Loading draft"
        description="Fetching the saved assessment draft."
      />
    )
  }

  if (status === 'error') {
    return (
      <ErrorState
        title="Authoring draft unavailable"
        description={
          errorMessage ??
          'A workspace membership is required before authoring can start.'
        }
      />
    )
  }

  if (status === 'composing' || !draft) {
    return (
      <div className="cast-authoring">
        <AssessmentDetailsForm
          organizationId={organizationId}
          onCreated={handleCreated}
        />
        <AuthoringAssistantPanel />
      </div>
    )
  }

  return (
    <div className="cast-authoring">
      <div className="cast-authoring__main">
        <AssessmentDetailsForm
          organizationId={organizationId}
          draft={draft}
          onSaved={(updated) => {
            setDraft(updated)
          }}
        />
        <QuestionBuilder
          organizationId={organizationId}
          draft={draft}
          onChanged={handleQuestionChange}
        />
      </div>
      <AuthoringAssistantPanel />
    </div>
  )
}

interface DetailsFormProps {
  organizationId: string
  draft?: DraftDetails
  onCreated: (draft: DraftDetails) => void
  onSaved?: (draft: DraftDetails) => void
}

function AssessmentDetailsForm({
  organizationId,
  draft,
  onCreated,
  onSaved,
}: DetailsFormProps) {
  const [title, setTitle] = useState(draft?.title ?? '')
  const [description, setDescription] = useState(draft?.description ?? '')
  const [duration, setDuration] = useState(String(draft?.duration_minutes ?? 45))
  const [scheduledAt, setScheduledAt] = useState(draft?.scheduled_at ?? '')
  const [threshold, setThreshold] = useState(String(draft?.score_threshold ?? 0))
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setFormError(null)
    const body: DraftInput = {
      title,
      description,
      duration_minutes: Number(duration),
      scheduled_at: scheduledAt === '' ? null : scheduledAt,
      score_threshold: Number(threshold),
    }
    try {
      if (draft) {
        const updated = await authoringApi.updateDraft(organizationId, draft.id, {
          ...body,
          revision: draft.revision,
        })
        onSaved?.(updated)
      } else {
        const created = await authoringApi.createDraft(organizationId, body)
        await onCreated(created)
      }
    } catch (error) {
      setFormError(
        error instanceof ApiRequestError
          ? error.message
          : 'The draft details could not be saved.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card title="Assessment details" className="cast-authoring__details">
      <form className="cast-authoring__form" onSubmit={(event) => void submit(event)}>
        <label className="cast-authoring__field">
          <span>Name</span>
          <input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            required
            maxLength={120}
          />
        </label>
        <label className="cast-authoring__field">
          <span>Description</span>
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            rows={3}
            maxLength={4000}
          />
        </label>
        <div className="cast-authoring__row">
          <label className="cast-authoring__field">
            <span>Duration (minutes)</span>
            <input
              type="number"
              min={1}
              max={480}
              value={duration}
              onChange={(event) => setDuration(event.target.value)}
              required
            />
          </label>
          <label className="cast-authoring__field">
            <span>Scheduled start</span>
            <input
              type="datetime-local"
              value={scheduledAt}
              onChange={(event) => setScheduledAt(event.target.value)}
            />
          </label>
          <label className="cast-authoring__field">
            <span>Score threshold</span>
            <input
              type="number"
              min={0}
              value={threshold}
              onChange={(event) => setThreshold(event.target.value)}
              required
            />
          </label>
        </div>
        {formError ? (
          <p className="cast-authoring__error" role="alert">
            {formError}
          </p>
        ) : null}
        <Button type="submit" disabled={busy}>
          {draft ? 'Save details' : 'Create draft'}
        </Button>
        {draft ? (
          <p className="cast-authoring__meta">
            Draft revision {draft.revision} · last updated {draft.updated_at}
          </p>
        ) : null}
      </form>
    </Card>
  )
}

/**
 * Optional authoring assistant placeholder. AI proposal acceptance belongs
 * to CAST-41; this panel keeps the unavailable state explicit.
 */
function AuthoringAssistantPanel() {
  return (
    <Card title="Authoring assistant" className="cast-authoring__assistant">
      <p>
        The authoring assistant is not connected yet. Suggestions will appear
        here for review before anything is applied to the draft.
      </p>
    </Card>
  )
}
