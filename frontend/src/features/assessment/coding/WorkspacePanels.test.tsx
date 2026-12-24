import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import {
  CodingWorkspacePanels,
  WORKSPACE_FIXTURE,
} from './WorkspacePanels'

describe('CodingWorkspacePanels', () => {
  it('renders the workspace fixture with language, budget, and actions', () => {
    render(<CodingWorkspacePanels />)

    expect(screen.getByRole('heading', { name: 'Coding workspace' })).toBeVisible()
    expect(screen.getByText(`Attempt ${WORKSPACE_FIXTURE.sessionId}`)).toBeVisible()
    expect(screen.getByText('45 minutes')).toBeVisible()
    expect(
      screen.getByText('Run against the sample cases'),
    ).toBeVisible()
  })

  it('selects a file from the tree and opens it in the editor', async () => {
    const user = userEvent.setup()
    render(<CodingWorkspacePanels />)

    const firstFile = screen.getByRole('button', {
      name: /main\.py/,
    })
    expect(firstFile).toHaveAttribute('aria-current', 'true')
    expect(screen.getByText(/def solve/)).toBeVisible()

    await user.click(
      screen.getByRole('button', { name: /NOTES\.md/ }),
    )

    expect(
      screen.getByRole('button', { name: /NOTES\.md/ }),
    ).toHaveAttribute('aria-current', 'true')
    expect(firstFile).not.toHaveAttribute('aria-current')
    expect(screen.getByText(/Scratch pad/)).toBeVisible()
  })

  it('collapses and expands the file tree', async () => {
    const user = userEvent.setup()
    render(<CodingWorkspacePanels />)

    const toggle = screen.getByRole('button', { name: 'Collapse files' })
    expect(toggle).toHaveAttribute('aria-expanded', 'true')

    await user.click(toggle)

    const collapsed = screen.getByRole('button', { name: 'Expand files' })
    expect(collapsed).toHaveAttribute('aria-expanded', 'false')
    expect(
      screen.queryByRole('button', { name: /main\.py/ }),
    ).not.toBeInTheDocument()

    await user.click(collapsed)
    expect(
      screen.getByRole('button', { name: /main\.py/ }),
    ).toBeInTheDocument()
  })

  it('shows recorded job results and authorized artifact metadata', () => {
    render(<CodingWorkspacePanels />)

    expect(screen.getByText('Succeeded')).toBeVisible()
    expect(screen.getByText('Failed')).toBeVisible()
    expect(screen.getByText('run-001.log')).toBeVisible()
    expect(screen.getByText('verify-002.report')).toBeVisible()
  })

  it('keeps a distinct unavailable runner state while editing stays available', () => {
    render(<CodingWorkspacePanels runnerState="unavailable" />)

    expect(screen.getByRole('status')).toHaveTextContent(
      'Execution is unavailable',
    )
    expect(
      screen.getByRole('button', { name: /main\.py/ }),
    ).toBeEnabled()
    expect(screen.getByText(/def solve/)).toBeVisible()
    expect(screen.getByRole('button', { name: 'Run' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Submit' })).toBeDisabled()
  })

  it('keeps run and submit actions distinct', () => {
    render(<CodingWorkspacePanels />)

    expect(
      screen.getByRole('button', { name: 'Run' }),
    ).not.toBe(screen.getByRole('button', { name: 'Submit' }))
    expect(screen.getByRole('button', { name: 'Run' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Submit' })).toBeDisabled()
  })
})
