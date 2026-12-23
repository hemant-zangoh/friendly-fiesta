import { useState } from 'react'
import { AuthLayout, navigateTo } from '../AuthPages'
import { Button } from '../../../shared/ui'

export interface CheckEmailPageProps {
  onResend: () => Promise<void>
}

/**
 * Check-email confirmation for password recovery (CAST-53). The 30-minute
 * expiry matches the single-use recovery contract in CAST-24. Resend gives
 * neutral feedback and never confirms whether the account exists.
 */
export function CheckEmailPage({ onResend }: CheckEmailPageProps) {
  const [status, setStatus] = useState<string | null>(null)
  const [resending, setResending] = useState(false)

  async function handleResend() {
    setResending(true)
    try {
      await onResend()
      setStatus('If the account exists, a new recovery email is on its way.')
    } finally {
      setResending(false)
    }
  }

  return (
    <AuthLayout title="Check your email">
      <div className="cast-auth__check">
        <svg
          className="cast-auth__icon"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          aria-hidden="true"
          focusable="false"
        >
          <rect x="3" y="5" width="18" height="14" rx="2" />
          <path d="m3 7 9 6 9-6" />
        </svg>
        <p>We sent recovery instructions to your email address.</p>
        <p>The link expires in 30 minutes.</p>
        {status ? (
          <p className="cast-auth__notice" role="status">
            {status}
          </p>
        ) : null}
        <Button
          onClick={() => navigateTo('/sign-in')}
          disabled={resending}
        >
          Back to sign in
        </Button>
        <Button
          variant="secondary"
          onClick={() => void handleResend()}
          disabled={resending}
        >
          {resending ? 'Resending…' : 'Resend email'}
        </Button>
      </div>
    </AuthLayout>
  )
}
