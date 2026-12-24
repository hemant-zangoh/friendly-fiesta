import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiRequestError } from '../../../../shared/api'
import { Button, Card, EmptyState } from '../../../../shared/ui'
import { EditRubricDialog } from '../rubric/EditRubricDialog'
import {
  authoringApi,
  QUESTION_TYPES,
  type AuthoringQuestion,
  type DraftDetails,
  type QuestionType,
} from '../CreateAssessmentPage'

export interface QuestionBuilderProps {
  organizationId: string
  draft: DraftDetails
  onChanged: () => void
}

export function QuestionBuilder({
  organizationId,
  draft,
  onChanged,
}: QuestionBuilderProps) {
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [rubricQuestion, setRubricQuestion] = useState<AuthoringQuestion | null>(
    null,
  )
  const [actionError, setActionError] = useState<string | null>(null)

  const run = async (action: () => Promise<unknown>) => {
    setActionError(null)
    try {
      await action()
      onChanged()
    } catch (error) {
      setActionError(
        error instanceof ApiRequestError
          ? error.message
          : 'The question bank could not be updated.',
      )
    }
  }

  const move = (question: AuthoringQuestion, direction: -1 | 1) => {
    const ids = draft.questions.map((item) => item.id)
    const target = question.position - 1 + direction
    if (target < 0 || target >= ids.length) {
      return
    }
    const next = [...ids]
    ;[next[question.position - 1], next[target]] = [next[target], next[question.position - 1]]
    void run(() => authoringApi.reorderQuestions(organizationId, draft.id, next))
  }

  return (
    <Card title="Question builder" className="cast-authoring__questions">
      <div className="cast-authoring__coverage" role="group" aria-label="Coverage and time budget">
        <p>
          <span className="cast-authoring__coverage-value">{draft.questions.length}</span>
          <span>questions saved</span>
        </p>
        <p>
          <span className="cast-authoring__coverage-value">{draft.total_points}</span>
          <span>points budget</span>
        </p>
        <p>
          <span className="cast-authoring__coverage-value">{draft.score_threshold}</span>
          <span>pass threshold</span>
        </p>
      </div>
      <NewQuestionForm
        organizationId={organizationId}
        draftId={draft.id}
        onDone={onChanged}
        onError={setActionError}
      />
      {actionError ? (
        <p className="cast-authoring__error" role="alert">
          {actionError}
        </p>
      ) : null}
      {draft.questions.length === 0 ? (
        <EmptyState
          title="No questions yet"
          description="Add the first question to start building the bank."
        />
      ) : (
        <ol className="cast-authoring__rows">
          {draft.questions.map((question) => {
            const expanded = expandedId === question.id
            return (
              <li key={question.id} className="cast-authoring__row">
                <div className="cast-authoring__row-head">
                  <button
                    type="button"
                    className="cast-authoring__row-toggle"
                    aria-expanded={expanded}
                    onClick={() => setExpandedId(expanded ? null : question.id)}
                  >
                    <span className="cast-authoring__row-position">{question.position}</span>
                    <span className="cast-authoring__row-prompt">{question.prompt}</span>
                    <span className="cast-authoring__row-points">
                      {question.points_max} pts
                    </span>
                  </button>
                  <span className="cast-authoring__row-actions">
                    <Button
                      variant="secondary"
                      aria-label={`Move question ${question.position} up`}
                      disabled={question.position === 1}
                      onClick={() => move(question, -1)}
                    >
                      Up
                    </Button>
                    <Button
                      variant="secondary"
                      aria-label={`Move question ${question.position} down`}
                      disabled={question.position === draft.questions.length}
                      onClick={() => move(question, 1)}
                    >
                      Down
                    </Button>
                    <Button
                      variant="secondary"
                      onClick={() => setRubricQuestion(question)}
                    >
                      Edit rubric
                    </Button>
                    <Button
                      variant="secondary"
                      aria-label={`Delete question ${question.position}`}
                      onClick={() =>
                        void run(() =>
                          authoringApi.deleteQuestion(
                            organizationId,
                            draft.id,
                            question.id,
                          ),
                        )
                      }
                    >
                      Delete
                    </Button>
                  </span>
                </div>
                {expanded ? (
                  <QuestionDetail question={question} />
                ) : null}
              </li>
            )
          })}
        </ol>
      )}
      <EditRubricDialog
        question={rubricQuestion}
        organizationId={organizationId}
        draftId={draft.id}
        onDismiss={() => setRubricQuestion(null)}
        onSaved={onChanged}
      />
    </Card>
  )
}

function QuestionDetail({ question }: { question: AuthoringQuestion }) {
  return (
    <div className="cast-authoring__detail">
      <p>
        <strong>Type:</strong>{' '}
        {QUESTION_TYPES.find((item) => item.value === question.question_type)?.label ??
          question.question_type}
      </p>
      <p>
        <strong>Requirements:</strong>{' '}
        {question.requirements === '' ? 'None recorded' : question.requirements}
      </p>
      <p>
        <strong>AI policy:</strong>{' '}
        {question.ai_policy_enabled ? 'Assistant suggestions allowed' : 'Assistant suggestions off'}
      </p>
      <div className="cast-authoring__rubric-preview">
        {question.rubric.length === 0 ? (
          <p>No rubric criteria yet.</p>
        ) : (
          question.rubric.map((criterion) => (
            <p key={criterion.id}>
              <strong>{criterion.label}:</strong>{' '}
              {criterion.levels
                .map((level) =>
                  level.description === null
                    ? `${level.max_points} pts (unfilled)`
                    : `${level.max_points} pts — ${level.description}`,
                )
                .join(' · ')}
            </p>
          ))
        )}
      </div>
    </div>
  )
}

interface NewQuestionFormProps {
  organizationId: string
  draftId: string
  onDone: () => void
  onError: (message: string | null) => void
}

function NewQuestionForm({
  organizationId,
  draftId,
  onDone,
  onError,
}: NewQuestionFormProps) {
  const [questionType, setQuestionType] = useState<QuestionType>('short_text')
  const [prompt, setPrompt] = useState('')
  const [points, setPoints] = useState('5')
  const [aiPolicy, setAiPolicy] = useState(false)
  const [busy, setBusy] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    onError(null)
    try {
      await authoringApi.createQuestion(organizationId, draftId, {
        question_type: questionType,
        prompt,
        points_max: Number(points),
        requirements: '',
        ai_policy_enabled: aiPolicy,
        rubric: [],
      })
      setPrompt('')
      onDone()
    } catch (error) {
      onError(
        error instanceof ApiRequestError
          ? error.message
          : 'The question could not be created.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="cast-authoring__new" onSubmit={(event) => void submit(event)}>
      <label className="cast-authoring__field">
        <span>Question type</span>
        <select
          value={questionType}
          onChange={(event) => setQuestionType(event.target.value as QuestionType)}
        >
          {QUESTION_TYPES.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </select>
      </label>
      <label className="cast-authoring__field cast-authoring__field--grow">
        <span>Prompt</span>
        <input
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          required
          maxLength={4000}
        />
      </label>
      <label className="cast-authoring__field">
        <span>Points</span>
        <input
          type="number"
          min={0}
          max={1000}
          value={points}
          onChange={(event) => setPoints(event.target.value)}
          required
        />
      </label>
      <label className="cast-authoring__field cast-authoring__field--check">
        <input
          type="checkbox"
          checked={aiPolicy}
          onChange={(event) => setAiPolicy(event.target.checked)}
        />
        <span>AI policy</span>
      </label>
      <Button type="submit" disabled={busy}>
        Create question
      </Button>
    </form>
  )
}
