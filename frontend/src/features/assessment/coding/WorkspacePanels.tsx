/**
 * Candidate coding workspace composition (CAST-36 / CAST-PLAN-08, slice 1).
 *
 * Read-only three-panel layout — files, editor, and Run & verify — rendered
 * against a typed attempt fixture. The live attempt boundary (CAST-55) and
 * the session execution endpoints (slice 2) are not wired yet, so run and
 * submit stay disabled behind an explicit unavailable runner state while
 * editing and draft access are preserved. No design export was supplied with
 * this task; geometry stays prompt-based pending the PNG pack.
 */

import { useState } from 'react'

import { Button } from '../../../shared/ui'
import {
  ExecutionPanels,
  FileTreePanel,
  type ExecutionArtifact,
  type ExecutionJob,
  type RunnerAvailability,
  type WorkspaceAction,
  type WorkspaceFile,
} from './ExecutionPanels'
import './workspace.css'

export interface CodingWorkspaceFixture {
  sessionId: string
  language: string
  allowedLanguages: string[]
  timeBudgetMinutes: number
  actions: WorkspaceAction[]
  files: WorkspaceFile[]
  jobs: ExecutionJob[]
  artifacts: ExecutionArtifact[]
}

/**
 * Named test/screenshot fixture only. Live content comes from the typed
 * session API once CAST-55 wires the attempt boundary.
 */
export const WORKSPACE_FIXTURE: CodingWorkspaceFixture = {
  sessionId: 'sess_fixture_001',
  language: 'python',
  allowedLanguages: ['python', 'typescript'],
  timeBudgetMinutes: 45,
  actions: [
    { id: 'action_run', label: 'Run against the sample cases' },
    { id: 'action_verify', label: 'Verify against the full suite' },
  ],
  files: [
    {
      id: 'file_main',
      name: 'main.py',
      path: '/workspace/main.py',
      language: 'python',
      content: 'def solve(numbers):\n    return sum(numbers)\n',
    },
    {
      id: 'file_tests',
      name: 'test_main.py',
      path: '/workspace/test_main.py',
      language: 'python',
      content: 'from main import solve\n\n\ndef test_solve():\n    assert solve([1, 2]) == 3\n',
    },
    {
      id: 'file_notes',
      name: 'NOTES.md',
      path: '/workspace/NOTES.md',
      language: 'markdown',
      content: '# Scratch pad\n\nLocal notes only; not part of the graded run.\n',
    },
  ],
  jobs: [
    {
      id: 'job_001',
      actionId: 'action_run',
      status: 'succeeded',
      language: 'python',
      summary: 'Sample cases passed in 2.1s.',
    },
    {
      id: 'job_002',
      actionId: 'action_verify',
      status: 'failed',
      language: 'python',
      summary: '1 of 3 assertions failed.',
    },
  ],
  artifacts: [
    {
      id: 'artifact_001',
      name: 'run-001.log',
      kind: 'log',
      sizeBytes: 2048,
      jobId: 'job_001',
    },
    {
      id: 'artifact_002',
      name: 'verify-002.report',
      kind: 'report',
      sizeBytes: 4096,
      jobId: 'job_002',
    },
  ],
}

export interface CodingWorkspacePanelsProps {
  runnerState?: RunnerAvailability
  attempt?: CodingWorkspaceFixture
}

export function CodingWorkspacePanels({
  runnerState = 'ready',
  attempt = WORKSPACE_FIXTURE,
}: CodingWorkspacePanelsProps) {
  const [selectedFileId, setSelectedFileId] = useState<string | null>(
    attempt.files[0]?.id ?? null,
  )
  const [filesExpanded, setFilesExpanded] = useState(true)

  const selectedFile =
    attempt.files.find((file) => file.id === selectedFileId) ?? null
  const selectedAction = attempt.actions[0] ?? null
  const runnerReady = runnerState === 'ready'

  return (
    <section className="cast-workspace" aria-label="Coding workspace">
      <header className="cast-workspace__header">
        <div>
          <h2 className="cast-workspace__title">Coding workspace</h2>
          <p className="cast-workspace__subtitle">
            Attempt {attempt.sessionId}
          </p>
        </div>
        <dl className="cast-workspace__meta">
          <div>
            <dt>Language</dt>
            <dd>
              {attempt.language}
              {' · allowed: '}
              {attempt.allowedLanguages.join(', ')}
            </dd>
          </div>
          <div>
            <dt>Time budget</dt>
            <dd>{attempt.timeBudgetMinutes} minutes</dd>
          </div>
        </dl>
      </header>

      <div
        className={[
          'cast-workspace__layout',
          filesExpanded ? '' : 'cast-workspace__layout--files-collapsed',
        ]
          .filter(Boolean)
          .join(' ')}
      >
        <FileTreePanel
          files={attempt.files}
          selectedFileId={selectedFileId}
          onSelect={setSelectedFileId}
          expanded={filesExpanded}
          onToggleExpanded={() => setFilesExpanded((open) => !open)}
        />

        <div className="cast-workspace__editor" aria-label="Editor">
          {selectedFile ? (
            <>
              <p className="cast-workspace__editor-path">{selectedFile.path}</p>
              <pre className="cast-workspace__editor-content">
                <code>{selectedFile.content}</code>
              </pre>
            </>
          ) : (
            <p className="cast-workspace__panel-empty">
              Select a file to open it in the editor.
            </p>
          )}
        </div>

        <ExecutionPanels
          runnerState={runnerState}
          selectedAction={selectedAction}
          jobs={attempt.jobs}
          artifacts={attempt.artifacts}
        />
      </div>

      <footer className="cast-workspace__footer">
        <p id="cast-workspace-run-hint" className="cast-workspace__run-hint">
          {runnerReady
            ? 'Runs execute in an isolated sandbox once session execution is wired (slice 2).'
            : 'The execution runner is unavailable. Your edits and saved answers are preserved.'}
        </p>
        <div className="cast-workspace__actions">
          <Button
            variant="secondary"
            disabled
            aria-describedby="cast-workspace-run-hint"
          >
            Run
          </Button>
          <Button disabled aria-describedby="cast-workspace-run-hint">
            Submit
          </Button>
        </div>
      </footer>
    </section>
  )
}
