/**
 * Candidate coding workspace execution panels (CAST-36 / CAST-PLAN-08,
 * slice 1).
 *
 * Read-only rendering of the file tree, the selected approved action, job
 * results, and artifact metadata against a typed attempt fixture. The
 * session execution endpoints land with slice 2 and the live attempt
 * boundary with CAST-55, so nothing here fetches or mutates anything.
 * No design export was supplied with this task; geometry stays prompt-based
 * in line with the CAST-26/CAST-30 precedent.
 */

export type RunnerAvailability = 'loading' | 'ready' | 'unavailable'

export type JobStatus =
  | 'queued'
  | 'running'
  | 'succeeded'
  | 'failed'
  | 'canceled'
  | 'timed_out'

export interface WorkspaceFile {
  id: string
  name: string
  path: string
  language: string
  content: string
}

export interface WorkspaceAction {
  id: string
  label: string
}

export interface ExecutionJob {
  id: string
  actionId: string
  status: JobStatus
  language: string
  summary: string
}

export interface ExecutionArtifact {
  id: string
  name: string
  kind: 'log' | 'report' | 'data'
  sizeBytes: number
  jobId: string
}

const JOB_STATUS_LABELS: Record<JobStatus, string> = {
  queued: 'Queued',
  running: 'Running',
  succeeded: 'Succeeded',
  failed: 'Failed',
  canceled: 'Canceled',
  timed_out: 'Timed out',
}

export function jobStatusLabel(status: JobStatus): string {
  return JOB_STATUS_LABELS[status]
}

export interface FileTreePanelProps {
  files: WorkspaceFile[]
  selectedFileId: string | null
  onSelect: (fileId: string) => void
  expanded: boolean
  onToggleExpanded: () => void
}

export function FileTreePanel({
  files,
  selectedFileId,
  onSelect,
  expanded,
  onToggleExpanded,
}: FileTreePanelProps) {
  return (
    <nav
      className="cast-workspace__files"
      aria-label="Workspace files"
      data-expanded={expanded ? 'true' : 'false'}
    >
      <div className="cast-workspace__panel-head">
        <h3 className="cast-workspace__panel-title">Files</h3>
        <button
          type="button"
          className="cast-workspace__collapse"
          aria-expanded={expanded}
          aria-controls="cast-workspace-file-list"
          onClick={onToggleExpanded}
        >
          {expanded ? 'Collapse files' : 'Expand files'}
        </button>
      </div>
      {expanded ? (
        files.length === 0 ? (
          <p className="cast-workspace__panel-empty">
            No workspace files are published for this attempt.
          </p>
        ) : (
          <ul id="cast-workspace-file-list" className="cast-workspace__file-list">
            {files.map((file) => (
              <li key={file.id}>
                <button
                  type="button"
                  className="cast-workspace__file"
                  aria-current={file.id === selectedFileId ? 'true' : undefined}
                  onClick={() => onSelect(file.id)}
                >
                  <span className="cast-workspace__file-name">{file.name}</span>
                  <span className="cast-workspace__file-path">{file.path}</span>
                </button>
              </li>
            ))}
          </ul>
        )
      ) : null}
    </nav>
  )
}

export interface JobResultsPanelProps {
  jobs: ExecutionJob[]
  artifacts: ExecutionArtifact[]
}

export function JobResultsPanel({ jobs, artifacts }: JobResultsPanelProps) {
  return (
    <div className="cast-workspace__results">
      <section
        className="cast-workspace__result-section"
        aria-label="Run results"
      >
        <h3 className="cast-workspace__panel-title">Run results</h3>
        {jobs.length === 0 ? (
          <p className="cast-workspace__panel-empty">
            No runs have been recorded for this attempt.
          </p>
        ) : (
          <ul className="cast-workspace__job-list">
            {jobs.map((job) => (
              <li key={job.id} className="cast-workspace__job">
                <span className={`cast-workspace__job-status cast-workspace__job-status--${job.status}`}>
                  {jobStatusLabel(job.status)}
                </span>
                <span className="cast-workspace__job-language">{job.language}</span>
                <span className="cast-workspace__job-summary">{job.summary}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section
        className="cast-workspace__result-section"
        aria-label="Artifacts"
      >
        <h3 className="cast-workspace__panel-title">Artifacts</h3>
        {artifacts.length === 0 ? (
          <p className="cast-workspace__panel-empty">
            No artifacts are authorized for this attempt yet.
          </p>
        ) : (
          <ul className="cast-workspace__artifact-list">
            {artifacts.map((artifact) => (
              <li key={artifact.id} className="cast-workspace__artifact">
                <span className="cast-workspace__artifact-name">{artifact.name}</span>
                <span className="cast-workspace__artifact-meta">
                  {artifact.kind} · {artifact.sizeBytes} bytes · run {artifact.jobId}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

export interface ExecutionPanelsProps extends JobResultsPanelProps {
  runnerState: RunnerAvailability
  selectedAction: WorkspaceAction | null
}

export function ExecutionPanels({
  runnerState,
  selectedAction,
  jobs,
  artifacts,
}: ExecutionPanelsProps) {
  return (
    <aside className="cast-workspace__execution" aria-label="Execution and artifacts">
      <div className="cast-workspace__action">
        <h3 className="cast-workspace__panel-title">Selected action</h3>
        {selectedAction ? (
          <p className="cast-workspace__action-label">{selectedAction.label}</p>
        ) : (
          <p className="cast-workspace__panel-empty">
            No approved action is configured for this attempt.
          </p>
        )}
      </div>
      {runnerState === 'loading' ? (
        <p className="cast-workspace__panel-empty" role="status">
          Connecting to the execution runner…
        </p>
      ) : runnerState === 'unavailable' ? (
        <p className="cast-workspace__runner-unavailable" role="status">
          Execution is unavailable right now. You can keep editing and your
          saved answers are kept; runs will resume when the runner returns.
        </p>
      ) : (
        <JobResultsPanel jobs={jobs} artifacts={artifacts} />
      )}
    </aside>
  )
}
