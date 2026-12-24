/**
 * Isolated candidate invitation client (CAST-29).
 *
 * Same-origin, cookie-authenticated requests to /api/v1/invitations. The
 * invitation token is a secret: it is returned by the server exactly once
 * (issue or resend), is held in component memory for the copy action only,
 * and is never stored in browser storage or logged.
 */

import { ApiRequestError } from '../../../shared/api'

export type InvitationStatus = 'invited' | 'accepted' | 'revoked'
export type DeliveryState = 'pending' | 'sent' | 'unavailable'

export interface Invitation {
  id: string
  organization_id: string
  assessment_id: string
  release_version: number
  candidate_email: string
  candidate_user_id: string | null
  group_label: string
  status: InvitationStatus
  delivery_state: DeliveryState
  expires_at: string | null
  last_reminded_at: string | null
  accepted_at: string | null
  revoked_at: string | null
  token_rotations: number
  created_at: string
  updated_at: string
}

export interface IssuedInvitation extends Invitation {
  token: string
}

export interface InvitationPage {
  items: Invitation[]
  limit: number
  next_cursor: string | null
}

export interface BulkItemResult {
  candidate_email: string
  status: 'created' | 'duplicate' | 'failed'
  reason: string | null
  invitation_id: string | null
  token: string | null
}

export interface BulkResult {
  items: BulkItemResult[]
  created: number
  duplicates: number
  failed: number
}

export interface ReleasedAssessment {
  id: string
  title: string
  status: 'scheduled' | 'published' | 'ended'
  current_version: number
}

interface ListOptions {
  assessmentId?: string
  limit?: number
  cursor?: string
}

async function parseError(response: Response): Promise<ApiRequestError> {
  let envelope: { code?: string; message?: string; details?: unknown[] } = {}
  try {
    envelope = (await response.json()) as typeof envelope
  } catch {
    // Non-JSON bodies keep the HTTP status and a generic message.
  }
  return new ApiRequestError(
    response.status,
    envelope.code ?? 'http_error',
    envelope.message ?? 'The request could not be completed.',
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

export function listInvitations(
  organizationId: string,
  options: ListOptions = {},
): Promise<InvitationPage> {
  const params = new URLSearchParams()
  if (options.assessmentId) {
    params.set('assessment_id', options.assessmentId)
  }
  if (options.limit !== undefined) {
    params.set('limit', String(options.limit))
  }
  if (options.cursor) {
    params.set('cursor', options.cursor)
  }
  const query = params.toString()
  return request<InvitationPage>(
    'GET',
    `/invitations/${encodeURIComponent(organizationId)}/invitations${
      query ? `?${query}` : ''
    }`,
  )
}

/**
 * Released assessments power the invitation picker. Read-only use of the
 * CAST-40 route; ownership stays with the authoring domain.
 */
export function listReleasedAssessments(
  organizationId: string,
): Promise<{ items: ReleasedAssessment[] }> {
  return request(
    'GET',
    `/authoring/${encodeURIComponent(organizationId)}/assessments?limit=100`,
  )
}

export function createInvitation(
  organizationId: string,
  body: {
    assessment_id: string
    candidate_email: string
    group_label?: string
    expires_at?: string
  },
): Promise<IssuedInvitation> {
  return request(
    'POST',
    `/invitations/${encodeURIComponent(organizationId)}/invitations`,
    body,
  )
}

export function bulkCreateInvitations(
  organizationId: string,
  body: {
    assessment_id: string
    expires_at?: string
    candidates: Array<{ email: string; group_label?: string }>
  },
): Promise<BulkResult> {
  return request(
    'POST',
    `/invitations/${encodeURIComponent(organizationId)}/invitations/bulk`,
    body,
  )
}

export function resendInvitation(
  organizationId: string,
  invitationId: string,
): Promise<IssuedInvitation> {
  return request(
    'POST',
    `/invitations/${encodeURIComponent(organizationId)}/invitations/${encodeURIComponent(
      invitationId,
    )}/resend`,
  )
}

export function remindInvitation(
  organizationId: string,
  invitationId: string,
): Promise<Invitation> {
  return request(
    'POST',
    `/invitations/${encodeURIComponent(organizationId)}/invitations/${encodeURIComponent(
      invitationId,
    )}/remind`,
  )
}

export function revokeInvitation(
  organizationId: string,
  invitationId: string,
): Promise<Invitation> {
  return request(
    'POST',
    `/invitations/${encodeURIComponent(organizationId)}/invitations/${encodeURIComponent(
      invitationId,
    )}/revoke`,
  )
}
