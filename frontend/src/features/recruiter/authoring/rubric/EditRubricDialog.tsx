import { useEffect, useState } from 'react'
import { ApiRequestError } from '../../../../shared/api'
import { Button, Dialog } from '../../../../shared/ui'
import {
  authoringApi,
  type AuthoringQuestion,
  type RubricCriterionInput,
} from '../CreateAssessmentPage'

interface LevelDraft {
  max_points: string
  description: string
}

interface CriterionDraft {
  label: string
  description: string
  levels: LevelDraft[]
}

export interface EditRubricDialogProps {
  question: AuthoringQuestion | null
  organizationId: string
  draftId: string
  onDismiss: () => void
  onSaved: () => void
}

function toDraft(question: AuthoringQuestion): CriterionDraft[] {
  return question.rubric.map((criterion) => ({
    label: criterion.label,
    description: criterion.description,
    levels: criterion.levels.map((level) => ({
      max_points: String(level.max_points),
      // An empty description is the explicit "unfilled" state.
      description: level.description ?? '',
    })),
  }))
}

export function EditRubricDialog({
  question,
  organizationId,
  draftId,
  onDismiss,
  onSaved,
}: EditRubricDialogProps) {
  const [criteria, setCriteria] = useState<CriterionDraft[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setCriteria(question ? toDraft(question) : [])
    setError(null)
  }, [question])

  const save = async () => {
    if (!question) {
      return
    }
    setBusy(true)
    setError(null)
    const rubric: RubricCriterionInput[] = criteria.map((criterion) => ({
      label: criterion.label,
      description: criterion.description,
      levels: criterion.levels.map((level) => ({
        max_points: Number(level.max_points),
        description: level.description === '' ? null : level.description,
      })),
    }))
    try {
      await authoringApi.updateQuestion(organizationId, draftId, question.id, {
        rubric,
      })
      onDismiss()
      onSaved()
    } catch (caught) {
      setError(
        caught instanceof ApiRequestError
          ? caught.message
          : 'The rubric could not be saved.',
      )
    } finally {
      setBusy(false)
    }
  }

  const updateLevel = (
    criterionIndex: number,
    levelIndex: number,
    field: keyof LevelDraft,
    value: string,
  ) => {
    setCriteria((current) =>
      current.map((criterion, index) =>
        index === criterionIndex
          ? {
              ...criterion,
              levels: criterion.levels.map((level, position) =>
                position === levelIndex ? { ...level, [field]: value } : level,
              ),
            }
          : criterion,
      ),
    )
  }

  const updateCriterion = (
    criterionIndex: number,
    field: 'label' | 'description',
    value: string,
  ) => {
    setCriteria((current) =>
      current.map((criterion, index) =>
        index === criterionIndex ? { ...criterion, [field]: value } : criterion,
      ),
    )
  }

  return (
    <Dialog
      open={question !== null}
      title="Edit evaluation rubric"
      onDismiss={onDismiss}
      footer={
        <>
          <Button variant="secondary" onClick={onDismiss} disabled={busy}>
            Cancel
          </Button>
          <Button onClick={() => void save()} disabled={busy}>
            Save rubric
          </Button>
        </>
      }
    >
      {question ? (
        <div className="cast-rubric">
          <p className="cast-rubric__banner">
            <strong>{question.prompt}</strong> · {question.points_max} points
            maximum
          </p>
          {error ? (
            <p className="cast-authoring__error" role="alert">
              {error}
            </p>
          ) : null}
          {criteria.length === 0 ? (
            <p>No criteria yet. Add one to define scored levels.</p>
          ) : null}
          <table className="cast-rubric__matrix">
            <caption className="cast-rubric__caption">
              Criterion-by-score matrix. Levels left blank stay explicitly
              unfilled.
            </caption>
            <thead>
              <tr>
                <th scope="col">Criterion</th>
                <th scope="col">Score levels (points — description)</th>
              </tr>
            </thead>
            <tbody>
              {criteria.map((criterion, criterionIndex) => (
                <tr key={criterionIndex}>
                  <th scope="row">
                    <label className="cast-rubric__field">
                      <span>Name</span>
                      <input
                        value={criterion.label}
                        onChange={(event) =>
                          updateCriterion(criterionIndex, 'label', event.target.value)
                        }
                        required
                      />
                    </label>
                    <label className="cast-rubric__field">
                      <span>Guidance</span>
                      <textarea
                        value={criterion.description}
                        rows={2}
                        onChange={(event) =>
                          updateCriterion(
                            criterionIndex,
                            'description',
                            event.target.value,
                          )
                        }
                      />
                    </label>
                  </th>
                  <td>
                    {criterion.levels.map((level, levelIndex) => (
                      <div key={levelIndex} className="cast-rubric__level">
                        <label className="cast-rubric__field">
                          <span>Points</span>
                          <input
                            type="number"
                            min={0}
                            max={question.points_max}
                            value={level.max_points}
                            onChange={(event) =>
                              updateLevel(
                                criterionIndex,
                                levelIndex,
                                'max_points',
                                event.target.value,
                              )
                            }
                            required
                          />
                        </label>
                        <label className="cast-rubric__field">
                          <span>
                            {level.description === '' ? 'Unfilled' : 'Description'}
                          </span>
                          <input
                            value={level.description}
                            placeholder="Unfilled"
                            onChange={(event) =>
                              updateLevel(
                                criterionIndex,
                                levelIndex,
                                'description',
                                event.target.value,
                              )
                            }
                          />
                        </label>
                        <Button
                          variant="secondary"
                          aria-label={`Remove level ${levelIndex + 1}`}
                          onClick={() =>
                            setCriteria((current) =>
                              current.map((criterion, index) =>
                                index === criterionIndex
                                  ? {
                                      ...criterion,
                                      levels: criterion.levels.filter(
                                        (_, position) => position !== levelIndex,
                                      ),
                                    }
                                  : criterion,
                              ),
                            )
                          }
                        >
                          Remove
                        </Button>
                      </div>
                    ))}
                    <Button
                      variant="secondary"
                      disabled={criterion.levels.length >= 10}
                      onClick={() =>
                        setCriteria((current) =>
                          current.map((criterion, index) =>
                            index === criterionIndex
                              ? {
                                  ...criterion,
                                  levels: [
                                    ...criterion.levels,
                                    { max_points: '0', description: '' },
                                  ],
                                }
                              : criterion,
                          ),
                        )
                      }
                    >
                      Add level
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Button
            variant="secondary"
            disabled={criteria.length >= 10}
            onClick={() =>
              setCriteria((current) => [
                ...current,
                { label: '', description: '', levels: [{ max_points: '0', description: '' }] },
              ])
            }
          >
            Add criterion
          </Button>
        </div>
      ) : null}
    </Dialog>
  )
}
