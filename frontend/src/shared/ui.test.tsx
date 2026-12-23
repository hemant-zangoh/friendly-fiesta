import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Button, Dialog, EmptyState, ErrorState, LoadingState } from './ui'

function DialogHarness({ onDismiss }: { onDismiss: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button onClick={() => setOpen(true)}>Open dialog</Button>
      <Dialog
        open={open}
        title="Release assessment"
        onDismiss={() => {
          setOpen(false)
          onDismiss()
        }}
        footer={
          <Button onClick={() => setOpen(false)}>Close</Button>
        }
      >
        <p>Confirm the release details before proceeding.</p>
      </Dialog>
    </>
  )
}

describe('Dialog', () => {
  it('exposes an accessible name from its title and opens modal', async () => {
    const user = userEvent.setup()
    render(<DialogHarness onDismiss={vi.fn()} />)
    await user.click(screen.getByRole('button', { name: 'Open dialog' }))
    expect(
      screen.getByRole('dialog', { name: 'Release assessment' }),
    ).toHaveAttribute('aria-modal', 'true')
  })

  it('moves initial focus to the first focusable element inside the dialog', async () => {
    const user = userEvent.setup()
    render(<DialogHarness onDismiss={vi.fn()} />)
    await user.click(screen.getByRole('button', { name: 'Open dialog' }))
    expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus()
  })

  it('dismisses on Escape and restores focus to the trigger', async () => {
    const user = userEvent.setup()
    const onDismiss = vi.fn()
    render(<DialogHarness onDismiss={onDismiss} />)
    const trigger = screen.getByRole('button', { name: 'Open dialog' })
    await user.click(trigger)
    await user.keyboard('{Escape}')
    expect(onDismiss).toHaveBeenCalled()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })

  it('traps Tab focus inside the dialog', async () => {
    const user = userEvent.setup()
    render(<DialogHarness onDismiss={vi.fn()} />)
    await user.click(screen.getByRole('button', { name: 'Open dialog' }))
    await user.tab()
    expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus()
    await user.keyboard('{Shift>}')
    await user.tab()
    await user.keyboard('{/Shift}')
    expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus()
  })
})

describe('state and action primitives', () => {
  it('renders buttons with an accessible name', () => {
    render(<Button>Review submissions</Button>)
    expect(screen.getByRole('button', { name: 'Review submissions' })).toHaveAttribute(
      'type',
      'button',
    )
  })

  it('announces loading state via a live status region', () => {
    render(<LoadingState title="Loading recent assessments" />)
    expect(screen.getByRole('status')).toHaveTextContent(
      'Loading recent assessments',
    )
  })

  it('announces error state via an alert region', () => {
    render(<ErrorState title="Recent assessments are unavailable" />)
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Recent assessments are unavailable',
    )
  })

  it('shows an empty state with its action', () => {
    render(
      <EmptyState title="No recent assessments" action={<Button>Invite candidate</Button>} />,
    )
    expect(screen.getByRole('button', { name: 'Invite candidate' })).toBeEnabled()
  })
})
