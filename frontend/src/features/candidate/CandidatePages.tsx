import type { ReactNode } from 'react'
import './candidate.css'

/**
 * Candidate page furniture (CAST-25). Owns the candidate header and page
 * layout shared by the welcome and readiness screens, the released
 * assessment summary, and the preparation rules. All values are supplied
 * by the typed API from the invitation's released assessment; design
 * examples are never hardcoded here.
 */

export function CandidateHeader() {
  return (
    <header className="cast-candidate__header">
      <p className="cast-candidate__brand">Interview OS</p>
      <p className="cast-candidate__role">Candidate assessment</p>
    </header>
  )
}

export interface CandidateLayoutProps {
  children: ReactNode
}

/** Candidate page shell: header above a centered single-column main. */
export function CandidateLayout({ children }: CandidateLayoutProps) {
  return (
    <div className="cast-candidate-flow">
      <CandidateHeader />
      <main className="cast-candidate__main">{children}</main>
    </div>
  )
}

export interface AssessmentSummaryProps {
  title: string
  durationMinutes: number | null
  questionCount: number
}

/**
 * Section summary of the released assessment: title, duration, and
 * question count, populated from the invite's pinned release.
 */
export function AssessmentSummary({
  title,
  durationMinutes,
  questionCount,
}: AssessmentSummaryProps) {
  return (
    <dl className="cast-candidate__summary">
      <div className="cast-candidate__summary-row">
        <dt>Assessment</dt>
        <dd>{title}</dd>
      </div>
      <div className="cast-candidate__summary-row">
        <dt>Time limit</dt>
        <dd>
          {durationMinutes === null
            ? 'Set by your hiring team'
            : `${durationMinutes} minutes`}
        </dd>
      </div>
      <div className="cast-candidate__summary-row">
        <dt>Questions</dt>
        <dd>{questionCount}</dd>
      </div>
    </dl>
  )
}

const PREPARATION_RULES = [
  'Use a stable internet connection and a modern browser.',
  'Complete the device check and the non-scored practice sample before starting.',
  'The scored attempt starts only after you give consent and pass the checks.',
  'Once the scored attempt starts, the time limit runs without pausing.',
] as const

/** Preparation rules shown beneath the welcome summary and CTA. */
export function PreparationRules() {
  return (
    <section aria-labelledby="cast-candidate-rules">
      <h2 id="cast-candidate-rules">Before you begin</h2>
      <ul>
        {PREPARATION_RULES.map((rule) => (
          <li key={rule}>{rule}</li>
        ))}
      </ul>
    </section>
  )
}
