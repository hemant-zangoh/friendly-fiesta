import { useId, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ApiRequestError } from '../../shared/api'
import { Button } from '../../shared/ui'
import './auth.css'

/** Navigate within the minimal hash router owned by App (CAST-53). */
export function navigateTo(route: string): void {
  window.location.hash = route
}

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiRequestError && error.status !== 0 && error.message) {
    return error.message
  }
  return fallback
}

interface AuthLayoutProps {
  title: string
  description?: string
  children: ReactNode
}

/** Split auth shell: branded gradient rail beside the cream form pane. */
export function AuthLayout({ title, description, children }: AuthLayoutProps) {
  return (
    <div className="cast-auth">
      <aside className="cast-auth__rail">
        <p className="cast-auth__brand">Interview OS</p>
        <p className="cast-auth__value">
          Structured interviews, fair evidence, faster hiring decisions.
        </p>
      </aside>
      <main className="cast-auth__pane">
        <div className="cast-auth__column">
          <h1 className="cast-auth__title">{title}</h1>
          {description ? (
            <p className="cast-auth__description">{description}</p>
          ) : null}
          {children}
        </div>
      </main>
    </div>
  )
}

interface TextFieldProps {
  id: string
  label: string
  type: string
  value: string
  onChange: (value: string) => void
  autoComplete?: string
  hint?: string
}

function TextField({
  id,
  label,
  type,
  value,
  onChange,
  autoComplete,
  hint,
}: TextFieldProps) {
  return (
    <div className="cast-auth__field">
      <label className="cast-auth__label" htmlFor={id}>
        {label}
      </label>
      <input
        className="cast-auth__input"
        id={id}
        name={id}
        type={type}
        value={value}
        autoComplete={autoComplete}
        required
        aria-describedby={hint ? `${id}-hint` : undefined}
        onChange={(event) => onChange(event.target.value)}
      />
      {hint ? (
        <p className="cast-auth__hint" id={`${id}-hint`}>
          {hint}
        </p>
      ) : null}
    </div>
  )
}

export interface SignInPageProps {
  notice?: string | null
  onSignIn: (email: string, password: string) => Promise<void>
}

export function SignInPage({ notice, onSignIn }: SignInPageProps) {
  const emailId = useId()
  const passwordId = useId()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await onSignIn(email.trim(), password)
    } catch (caught) {
      setError(
        messageFor(caught, 'Sign-in failed. Check your credentials and try again.'),
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Sign in"
      description="Use your work account to open your workspace."
    >
      {notice ? (
        <p className="cast-auth__notice" role="status">
          {notice}
        </p>
      ) : null}
      <form className="cast-auth__form" onSubmit={handleSubmit} noValidate>
        <TextField
          id={emailId}
          label="Work email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={setEmail}
        />
        <TextField
          id={passwordId}
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
        />
        {error ? (
          <p className="cast-auth__error" role="alert">
            {error}
          </p>
        ) : null}
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
      <p className="cast-auth__links">
        <a href="#/forgot-password">Forgot password?</a>
      </p>
      <p className="cast-auth__links">
        New to Interview OS? <a href="#/register">Create account</a>
      </p>
    </AuthLayout>
  )
}

export interface RegisterPageProps {
  onRegistered: (
    displayName: string,
    email: string,
    password: string,
  ) => Promise<void>
}

export function RegisterPage({ onRegistered }: RegisterPageProps) {
  const nameId = useId()
  const emailId = useId()
  const passwordId = useId()
  const [displayName, setDisplayName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await onRegistered(displayName.trim(), email.trim(), password)
    } catch (caught) {
      setError(
        messageFor(caught, 'Registration failed. Review the fields and try again.'),
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Create account"
      description="Create your Interview OS account with a work email."
    >
      <form className="cast-auth__form" onSubmit={handleSubmit} noValidate>
        <TextField
          id={nameId}
          label="Account name"
          type="text"
          autoComplete="name"
          value={displayName}
          onChange={setDisplayName}
        />
        <TextField
          id={emailId}
          label="Work email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={setEmail}
        />
        <TextField
          id={passwordId}
          label="Password"
          type="password"
          autoComplete="new-password"
          hint="Use at least 12 characters."
          value={password}
          onChange={setPassword}
        />
        {error ? (
          <p className="cast-auth__error" role="alert">
            {error}
          </p>
        ) : null}
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
      <p className="cast-auth__links">
        Already have an account? <a href="#/sign-in">Sign in</a>
      </p>
    </AuthLayout>
  )
}

export interface ForgotPasswordPageProps {
  onRecover: (email: string) => Promise<void>
}

export function ForgotPasswordPage({ onRecover }: ForgotPasswordPageProps) {
  const emailId = useId()
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await onRecover(email.trim())
    } catch (caught) {
      setError(messageFor(caught, 'Recovery failed. Try again shortly.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Forgot password"
      description="Enter your work email and we will send recovery instructions."
    >
      <form className="cast-auth__form" onSubmit={handleSubmit} noValidate>
        <TextField
          id={emailId}
          label="Work email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={setEmail}
        />
        {error ? (
          <p className="cast-auth__error" role="alert">
            {error}
          </p>
        ) : null}
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Sending…' : 'Send recovery email'}
        </Button>
      </form>
      <p className="cast-auth__links">
        <a href="#/sign-in">Back to sign in</a>
      </p>
    </AuthLayout>
  )
}

export interface ResetPasswordPageProps {
  token: string | null
  onReset: (token: string, password: string) => Promise<void>
}

export function ResetPasswordPage({ token, onReset }: ResetPasswordPageProps) {
  const passwordId = useId()
  const confirmId = useId()
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (!token) {
    return (
      <AuthLayout title="Reset password">
        <p className="cast-auth__error" role="alert">
          This reset link is invalid or expired. Request a new recovery email.
        </p>
        <p className="cast-auth__links">
          <a href="#/sign-in">Back to sign in</a>
        </p>
      </AuthLayout>
    )
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password !== confirmation) {
      setError('Passwords do not match.')
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      await onReset(token as string, password)
    } catch (caught) {
      setError(
        messageFor(
          caught,
          'This reset link is invalid or expired. Request a new recovery email.',
        ),
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Reset password"
      description="Choose a new password for your account."
    >
      <form className="cast-auth__form" onSubmit={handleSubmit} noValidate>
        <TextField
          id={passwordId}
          label="New password"
          type="password"
          autoComplete="new-password"
          hint="Use at least 12 characters."
          value={password}
          onChange={setPassword}
        />
        <TextField
          id={confirmId}
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          value={confirmation}
          onChange={setConfirmation}
        />
        {error ? (
          <p className="cast-auth__error" role="alert">
            {error}
          </p>
        ) : null}
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Updating…' : 'Update password'}
        </Button>
      </form>
      <p className="cast-auth__links">
        <a href="#/sign-in">Back to sign in</a>
      </p>
    </AuthLayout>
  )
}
