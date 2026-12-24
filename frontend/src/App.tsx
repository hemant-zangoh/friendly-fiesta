import { useCallback, useEffect, useState } from 'react'
import {
  ForgotPasswordPage,
  RegisterPage,
  ResetPasswordPage,
  SignInPage,
  navigateTo,
} from './features/auth/AuthPages'
import { CheckEmailPage } from './features/auth/recovery/CheckEmailPage'
import { AssessmentWelcomePage } from './features/candidate/entry/AssessmentWelcomePage'
import { ReadinessPage } from './features/candidate/readiness/ReadinessPage'
import { ChallengeOverview } from './features/candidate/ChallengeOverview'
import { QuestionsOverviewPage } from './features/candidate/questions/QuestionsOverviewPage'
import { UnavailableLinkCard } from './features/candidate/CandidateModals'
import { useAuthSession } from './features/auth/session/useAuthSession'
import { CreateAssessmentPage } from './features/recruiter/authoring/CreateAssessmentPage'
import { DASHBOARD_NAV_ITEMS } from './features/recruiter/RecruiterPages'
import { ManageCandidates } from './features/recruiter/ManageCandidates'
import { RecruiterDashboardPage } from './features/recruiter/dashboard/DashboardPage'
import { RecruiterShell } from './features/recruiter/shell/RecruiterShell'
import { api } from './shared/api'
import { applyDocumentLocale, resolveLocale } from './shared/i18n'
import { Button, EmptyState, ErrorState, LoadingState } from './shared/ui'

/** Configured branding placeholder; real branding lands with a later ticket. */
const BRAND_NAME = 'Interview OS'
const LOCALE = resolveLocale()

const PUBLIC_ROUTES = new Set([
  '/sign-in',
  '/register',
  '/forgot-password',
  '/check-email',
  '/reset',
  '/invite',
])

interface HashRoute {
  path: string
  token: string | null
  invitation: string | null
  session: string | null
}

function parseHash(): HashRoute {
  const raw = window.location.hash.replace(/^#/, '')
  const [rawPath, rawQuery = ''] = raw.split('?')
  const path = rawPath
    ? rawPath.startsWith('/')
      ? rawPath
      : `/${rawPath}`
    : '/'
  const params = new URLSearchParams(rawQuery)
  return {
    path,
    token: params.get('token'),
    invitation: params.get('invitation'),
    session: params.get('session'),
  }
}

function useHashRoute(): HashRoute {
  const [route, setRoute] = useState<HashRoute>(parseHash)

  useEffect(() => {
    const onChange = () => setRoute(parseHash())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  return route
}

/**
 * Candidate invitation entry; deliberately separate from workspace sign-in.
 * The link token is only usable through the authenticated accept flow, so
 * this page reports one safe unavailable result and reveals no account data.
 */
function CandidateInviteEntry() {
  return (
    <div className="cast-invite">
      <h1>Assessment invitation</h1>
      <EmptyState
        title="Invitation unavailable"
        description="This invitation link is invalid, expired, or already used. Sign in with the invited account and ask your recruiter for a new invitation if you still need access."
      />
    </div>
  )
}

export default function App() {
  useEffect(() => {
    applyDocumentLocale(LOCALE)
  }, [])

  const session = useAuthSession()
  const route = useHashRoute()
  const [notice, setNotice] = useState<string | null>(null)
  const [recoveryEmail, setRecoveryEmail] = useState('')
  const { state } = session

  const handleSignIn = useCallback(
    async (email: string, password: string) => {
      await session.signIn(email, password)
      setNotice(null)
      navigateTo('/')
    },
    [session],
  )

  const handleSignOut = useCallback(async () => {
    await session.signOut()
    setNotice(null)
    navigateTo('/sign-in')
  }, [session])

  const handleRegister = useCallback(
    async (displayName: string, email: string, password: string) => {
      await api.register(displayName, email, password)
      setNotice('Account created. Verify your email, then sign in.')
      navigateTo('/sign-in')
    },
    [],
  )

  const handleRecover = useCallback(async (email: string) => {
    await api.requestPasswordRecovery(email)
    setRecoveryEmail(email)
    navigateTo('/check-email')
  }, [])

  const handleResend = useCallback(async () => {
    if (recoveryEmail) {
      await api.requestPasswordRecovery(recoveryEmail)
    }
  }, [recoveryEmail])

  const handleReset = useCallback(async (token: string, password: string) => {
    await api.resetPassword(token, password)
    setNotice('Password updated. Sign in with your new password.')
    navigateTo('/sign-in')
  }, [])

  if (state.status === 'loading') {
    return (
      <div className="cast-auth-gate">
        <LoadingState
          title="Checking your session"
          description="One moment while we verify your sign-in."
        />
      </div>
    )
  }

  if (state.status === 'retryNeeded') {
    return (
      <div className="cast-auth-gate">
        <ErrorState
          title="We could not verify your session"
          description="The connection to the server failed. Your session has not been cleared."
          action={<Button onClick={() => void session.refresh()}>Retry</Button>}
        />
      </div>
    )
  }

  if (state.status === 'signedOut') {
    switch (route.path) {
      case '/register':
        return <RegisterPage onRegistered={handleRegister} />
      case '/forgot-password':
        return <ForgotPasswordPage onRecover={handleRecover} />
      case '/check-email':
        return <CheckEmailPage onResend={handleResend} />
      case '/reset':
        return <ResetPasswordPage token={route.token} onReset={handleReset} />
      case '/invite':
        return <CandidateInviteEntry />
      default:
        return <SignInPage notice={notice} onSignIn={handleSignIn} />
    }
  }

  if (route.path === '/invite') {
    if (route.invitation) {
      return <AssessmentWelcomePage invitationId={route.invitation} />
    }
    return <CandidateInviteEntry />
  }

  if (route.path === '/readiness') {
    if (route.invitation) {
      return <ReadinessPage invitationId={route.invitation} />
    }
    return <UnavailableLinkCard />
  }

  if (route.path === '/challenge') {
    if (route.session) {
      return <ChallengeOverview sessionId={route.session} />
    }
    return <UnavailableLinkCard />
  }

  if (route.path === '/questions') {
    if (route.session) {
      return <QuestionsOverviewPage sessionId={route.session} />
    }
    return <UnavailableLinkCard />
  }

  if (!session.hasRole('recruiter')) {
    return (
      <div className="cast-candidate">
        <h1>Candidate area</h1>
        <p>
          Signed in as {state.user?.display_name}. The candidate assessment
          experience arrives in a later ticket; this area stays separate from
          recruiter workspaces.
        </p>
        <Button variant="secondary" onClick={() => void handleSignOut()}>
          Sign out
        </Button>
      </div>
    )
  }

  const onDashboardRoot =
    route.path === '/' ||
    route.path === '/dashboard' ||
    PUBLIC_ROUTES.has(route.path)
  const activeItemId = onDashboardRoot ? 'dashboard' : route.path.slice(1)
  const isCreateAssessment = route.path === '/assessments/new'
  const isManageCandidates = route.path === '/candidates'
  const authoringMembership = session.state.memberships.find(
    (membership) => membership.role_name === 'recruiter',
  )

  return (
    <>
      <div className="cast-session-bar">
        <span>{state.user?.display_name}</span>
        <Button variant="secondary" onClick={() => void handleSignOut()}>
          Sign out
        </Button>
      </div>
      <RecruiterShell
        locale={LOCALE}
        role="recruiter"
        brandName={BRAND_NAME}
        activeItemId={activeItemId}
        navItems={DASHBOARD_NAV_ITEMS}
      >
        {isCreateAssessment ? (
          <CreateAssessmentPage
            organizationId={authoringMembership?.organization_id ?? ''}
          />
        ) : isManageCandidates ? (
          <ManageCandidates
            organizationId={authoringMembership?.organization_id ?? ''}
          />
        ) : (
          <RecruiterDashboardPage />
        )}
      </RecruiterShell>
    </>
  )
}
