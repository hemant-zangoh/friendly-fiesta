/**
 * Typed same-origin API client (CAST-53).
 *
 * Requests use relative /api/v1 URLs and the HttpOnly session cookie. The
 * browser sends its own Origin header and the backend validates it; this
 * client never sets Origin and never stores tokens or session data in
 * browser storage.
 */

export interface ApiErrorDetail {
  loc: string[]
  type: string
  msg: string
}

export class ApiRequestError extends Error {
  readonly status: number
  readonly code: string
  readonly details: ApiErrorDetail[]

  constructor(
    status: number,
    code: string,
    message: string,
    details: ApiErrorDetail[] = [],
  ) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
    this.code = code
    this.details = details
  }

  get isNetworkFailure(): boolean {
    return this.status === 0
  }

  get isUnauthorized(): boolean {
    return this.status === 401
  }
}

interface ErrorEnvelope {
  code?: string
  message?: string
  details?: ApiErrorDetail[]
}

export interface AuthUser {
  id: string
  email: string
  display_name: string
  email_verified: boolean
}

export interface AuthMembership {
  organization_id: string
  organization_name: string
  role_id: string
  role_name: string
  permissions: string[]
}

export interface AuthSessionInfo {
  id: string
  expires_at: string
}

export interface AuthState {
  user: AuthUser
  memberships: AuthMembership[]
  session: AuthSessionInfo
}

export interface AuthAccepted {
  message: string
}

async function parseError(response: Response): Promise<ApiRequestError> {
  let envelope: ErrorEnvelope = {}
  try {
    envelope = (await response.json()) as ErrorEnvelope
  } catch {
    // Non-JSON bodies keep the HTTP status and a generic message.
  }
  return new ApiRequestError(
    response.status,
    envelope.code ?? 'http_error',
    envelope.message ?? 'The request could not be completed.',
    envelope.details ?? [],
  )
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      credentials: 'include',
      headers:
        body === undefined
          ? { Accept: 'application/json' }
          : { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiRequestError(0, 'network_error', 'Network request failed.')
  }
  if (!response.ok) {
    throw await parseError(response)
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export const api = {
  getSession: () => request<AuthState>('GET', '/auth/me'),
  signIn: (email: string, password: string) =>
    request<AuthState>('POST', '/auth/sign-in', { email, password }),
  signOut: () => request<void>('POST', '/auth/sign-out'),
  register: (displayName: string, email: string, password: string) =>
    request<AuthAccepted>('POST', '/auth/register', {
      display_name: displayName,
      email,
      password,
    }),
  requestPasswordRecovery: (email: string) =>
    request<AuthAccepted>('POST', '/auth/forgot-password', { email }),
  resetPassword: (token: string, password: string) =>
    request<AuthAccepted>('POST', '/auth/reset-password', { token, password }),
}
