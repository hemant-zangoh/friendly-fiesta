import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ApiRequestError,
  api,
  type AuthMembership,
  type AuthState,
  type AuthUser,
} from '../../../shared/api'

/**
 * Session gate state (CAST-53).
 *
 * 401 from /auth/me clears the session and returns the app to sign-in.
 * Network failures and 5xx responses keep protected content hidden and
 * surface an explicit Retry instead of forcing a logout.
 */

export type SessionStatus = 'loading' | 'authed' | 'signedOut' | 'retryNeeded'

export interface AuthSessionState {
  status: SessionStatus
  user: AuthUser | null
  memberships: AuthMembership[]
}

const SIGNED_OUT: AuthSessionState = {
  status: 'signedOut',
  user: null,
  memberships: [],
}

export interface AuthSession {
  state: AuthSessionState
  refresh: () => Promise<void>
  signIn: (email: string, password: string) => Promise<AuthState>
  signOut: () => Promise<void>
  hasRole: (roleName: string) => boolean
}

export function useAuthSession(): AuthSession {
  const [state, setState] = useState<AuthSessionState>({
    status: 'loading',
    user: null,
    memberships: [],
  })

  const refresh = useCallback(async () => {
    try {
      const session = await api.getSession()
      setState({
        status: 'authed',
        user: session.user,
        memberships: session.memberships,
      })
    } catch (error) {
      if (error instanceof ApiRequestError && error.isUnauthorized) {
        setState(SIGNED_OUT)
        return
      }
      setState((current) =>
        current.status === 'authed'
          ? { ...current, status: 'retryNeeded' }
          : { status: 'retryNeeded', user: null, memberships: [] },
      )
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const signIn = useCallback(async (email: string, password: string) => {
    const session = await api.signIn(email, password)
    setState({
      status: 'authed',
      user: session.user,
      memberships: session.memberships,
    })
    return session
  }, [])

  const signOut = useCallback(async () => {
    try {
      await api.signOut()
    } finally {
      setState(SIGNED_OUT)
    }
  }, [])

  const hasRole = useCallback(
    (roleName: string) =>
      state.memberships.some((membership) => membership.role_name === roleName),
    [state.memberships],
  )

  return useMemo(
    () => ({ state, refresh, signIn, signOut, hasRole }),
    [state, refresh, signIn, signOut, hasRole],
  )
}
