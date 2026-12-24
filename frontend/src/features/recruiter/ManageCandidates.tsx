/**
 * Manage candidates (CAST-29).
 *
 * Group-invite and individual-invite views over real invitation state, per
 * the written Plane prompts: lifecycle actions above the list, question of
 * assessment selection up front, and explicit loading, empty, error, and
 * unavailable states. Invitation tokens are one-time secrets held in
 * component memory only, so the copy action works for links issued or
 * resent during this session and never for stored secrets.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../shared/ui'
import {
  bulkCreateInvitations,
  createInvitation,
  listInvitations,
  listReleasedAssessments,
  remindInvitation,
  resendInvitation,
  revokeInvitation,
} from './invitations/api'
import type {
  BulkItemResult,
  BulkResult,
  Invitation,
  IssuedInvitation,
  ReleasedAssessment,
} from './invitations/api'
import './manage.css'

type ViewState = 'loading' | 'error' | 'ready'

interface ManageCandidatesProps {
  organizationId: string
}

function formatTimestamp(value: string | null): string {
  if (!value) {
    return '—'
  }
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

function invitationLink(token: string): string {
  return `${window.location.origin}/#/invite?token=${encodeURIComponent(token)}`
}

export function ManageCandidates({ organizationId }: ManageCandidatesProps) {
  const [viewState, setViewState] = useState<ViewState>('loading')
  const [invitations, setInvitations] = useState<Invitation[]>([])
  const [assessments, setAssessments] = useState<ReleasedAssessment[]>([])
  const [assessmentId, setAssessmentId] = useState('')
  const [candidateEmail, setCandidateEmail] = useState('')
  const [groupLabel, setGroupLabel] = useState('')
  const [bulkEmails, setBulkEmails] = useState('')
  const [bulkResult, setBulkResult] = useState<BulkResult | null>(null)
  const [sessionTokens, setSessionTokens] = useState<Record<string, string>>({})
  const [notice, setNotice] = useState<string | null>(null)
  const [noticeKind, setNoticeKind] = useState<'info' | 'error'>('info')
  const [busyAction, setBusyAction] = useState<string | null>(null)

  const load = useCallback(async () => {
    if (!organizationId) {
      setViewState('error')
      return
    }
    setViewState('loading')
    try {
      const [page, released] = await Promise.all([
        listInvitations(organizationId, { limit: 100 }),
        listReleasedAssessments(organizationId),
      ])
      setInvitations(page.items)
      setAssessments(released.items.filter((item) => item.status !== 'ended'))
      setAssessmentId((current) => current || released.items[0]?.id || '')
      setViewState('ready')
    } catch {
      setViewState('error')
    }
  }, [organizationId])

  useEffect(() => {
    void load()
  }, [load])

  const visibleInvitations = useMemo(
    () =>
      assessmentId
        ? invitations.filter((item) => item.assessment_id === assessmentId)
        : invitations,
    [invitations, assessmentId],
  )

  const reportError = useCallback((error: unknown) => {
    setNoticeKind('error')
    setNotice(
      error instanceof Error && error.message
        ? error.message
        : 'The action could not be completed. Try again.',
    )
  }, [])

  const rememberToken = useCallback((issued: IssuedInvitation) => {
    setSessionTokens((current) => ({ ...current, [issued.id]: issued.token }))
  }, [])

  const handleIndividualInvite = useCallback(async () => {
    if (!assessmentId || !candidateEmail.trim()) {
      return
    }
    setBusyAction('individual')
    setNotice(null)
    try {
      const issued = await createInvitation(organizationId, {
        assessment_id: assessmentId,
        candidate_email: candidateEmail.trim(),
        group_label: groupLabel.trim(),
      })
      rememberToken(issued)
      setCandidateEmail('')
      setNoticeKind('info')
      setNotice('Invitation issued. Copy the link now; it is shown only once.')
      await load()
    } catch (error) {
      reportError(error)
    } finally {
      setBusyAction(null)
    }
  }, [
    assessmentId,
    candidateEmail,
    groupLabel,
    load,
    organizationId,
    rememberToken,
    reportError,
  ])

  const handleBulkInvite = useCallback(async () => {
    const emails = bulkEmails
      .split(/\r?\n|,/)
      .map((entry) => entry.trim())
      .filter(Boolean)
    if (!assessmentId || emails.length === 0) {
      return
    }
    setBusyAction('bulk')
    setNotice(null)
    try {
      const result = await bulkCreateInvitations(organizationId, {
        assessment_id: assessmentId,
        candidates: emails.map((email) => ({
          email,
          group_label: groupLabel.trim(),
        })),
      })
      setBulkResult(result)
      const issuedTokens = result.items.filter(
        (item): item is BulkItemResult & { token: string } =>
          item.status === 'created' && Boolean(item.token) && Boolean(item.invitation_id),
      )
      if (issuedTokens.length > 0) {
        setSessionTokens((current) => {
          const next = { ...current }
          for (const item of issuedTokens) {
            if (item.invitation_id) {
              next[item.invitation_id] = item.token
            }
          }
          return next
        })
      }
      setBulkEmails('')
      setNoticeKind('info')
      setNotice(
        `Bulk invite finished: ${result.created} created, ${result.duplicates} duplicates, ${result.failed} failed.`,
      )
      await load()
    } catch (error) {
      reportError(error)
    } finally {
      setBusyAction(null)
    }
  }, [
    assessmentId,
    bulkEmails,
    groupLabel,
    load,
    organizationId,
    reportError,
  ])

  const handleResend = useCallback(
    async (invitation: Invitation) => {
      setBusyAction(`resend:${invitation.id}`)
      setNotice(null)
      try {
        rememberToken(await resendInvitation(organizationId, invitation.id))
        setNoticeKind('info')
        setNotice('Token rotated. Copy the new link now; it is shown only once.')
        await load()
      } catch (error) {
        reportError(error)
      } finally {
        setBusyAction(null)
      }
    },
    [load, organizationId, rememberToken, reportError],
  )

  const handleRemind = useCallback(
    async (invitation: Invitation) => {
      setBusyAction(`remind:${invitation.id}`)
      setNotice(null)
      try {
        await remindInvitation(organizationId, invitation.id)
        setNoticeKind('info')
        setNotice('Reminder recorded. Delivery follows the configured provider.')
        await load()
      } catch (error) {
        reportError(error)
      } finally {
        setBusyAction(null)
      }
    },
    [load, organizationId, reportError],
  )

  const handleRevoke = useCallback(
    async (invitation: Invitation) => {
      setBusyAction(`revoke:${invitation.id}`)
      setNotice(null)
      try {
        await revokeInvitation(organizationId, invitation.id)
        setSessionTokens((current) => {
          const next = { ...current }
          delete next[invitation.id]
          return next
        })
        setNoticeKind('info')
        setNotice('Invitation revoked. It can no longer be accepted.')
        await load()
      } catch (error) {
        reportError(error)
      } finally {
        setBusyAction(null)
      }
    },
    [load, organizationId, reportError],
  )

  const handleCopy = useCallback(async (invitation: Invitation) => {
    const token = sessionTokens[invitation.id]
    if (!token) {
      return
    }
    try {
      await navigator.clipboard.writeText(invitationLink(token))
      setNoticeKind('info')
      setNotice('Invitation link copied to the clipboard.')
    } catch {
      setNoticeKind('error')
      setNotice('Clipboard access was blocked. Copy the link manually.')
    }
  }, [sessionTokens])

  if (!organizationId) {
    return (
      <div className="manage-candidates">
        <ErrorState
          title="Workspace unavailable"
          description="No recruiter workspace is available for invitation management."
        />
      </div>
    )
  }

  return (
    <div className="manage-candidates">
      <h1 className="manage-candidates__heading">Manage candidates</h1>
      {notice ? (
        <p
          className={`manage-candidates__notice manage-candidates__notice--${noticeKind}`}
          role={noticeKind === 'error' ? 'alert' : 'status'}
          aria-live="polite"
        >
          {notice}
        </p>
      ) : null}

      <div className="manage-candidates__invite-grid">
        <Card title="Individual invite" className="manage-candidates__invite">
          <label className="manage-candidates__field">
            <span>Assessment release</span>
            <select
              value={assessmentId}
              onChange={(event) => setAssessmentId(event.target.value)}
            >
              <option value="">Select a release</option>
              {assessments.map((assessment) => (
                <option key={assessment.id} value={assessment.id}>
                  {assessment.title} (v{assessment.current_version})
                </option>
              ))}
            </select>
          </label>
          <label className="manage-candidates__field">
            <span>Candidate email</span>
            <input
              type="email"
              value={candidateEmail}
              onChange={(event) => setCandidateEmail(event.target.value)}
              autoComplete="off"
            />
          </label>
          <label className="manage-candidates__field">
            <span>Group label</span>
            <input
              type="text"
              value={groupLabel}
              onChange={(event) => setGroupLabel(event.target.value)}
              autoComplete="off"
            />
          </label>
          <Button
            onClick={() => void handleIndividualInvite()}
            disabled={
              busyAction === 'individual' || !assessmentId || !candidateEmail.trim()
            }
          >
            {busyAction === 'individual' ? 'Issuing…' : 'Issue invitation'}
          </Button>
        </Card>

        <Card title="Group invite" className="manage-candidates__invite">
          <p className="manage-candidates__hint">
            One email per line. Duplicates for the same release are reported
            without re-issuing.
          </p>
          <label className="manage-candidates__field">
            <span>Candidate emails</span>
            <textarea
              rows={5}
              value={bulkEmails}
              onChange={(event) => setBulkEmails(event.target.value)}
            />
          </label>
          <Button
            onClick={() => void handleBulkInvite()}
            disabled={
              busyAction === 'bulk' ||
              !assessmentId ||
              bulkEmails.trim().length === 0
            }
          >
            {busyAction === 'bulk' ? 'Inviting…' : 'Invite group'}
          </Button>
          {bulkResult ? (
            <ul className="manage-candidates__bulk-results" aria-label="Bulk invite results">
              {bulkResult.items.map((item) => (
                <li key={`${item.candidate_email}:${item.status}`}>
                  <span>{item.candidate_email}</span>
                  <span>{item.status}</span>
                  {item.reason ? <span>{item.reason}</span> : null}
                </li>
              ))}
            </ul>
          ) : null}
        </Card>
      </div>

      <Card title="Candidates" className="manage-candidates__list">
        {viewState === 'loading' ? (
          <LoadingState
            title="Loading candidates"
            description="Fetching invitations and released assessments."
          />
        ) : null}
        {viewState === 'error' ? (
          <ErrorState
            title="Candidates are unavailable"
            description="We could not load invitation data right now."
            action={<Button onClick={() => void load()}>Retry</Button>}
          />
        ) : null}
        {viewState === 'ready' && visibleInvitations.length === 0 ? (
          <EmptyState
            title="No candidates invited yet"
            description="Issue an individual or group invitation to build the candidate list."
          />
        ) : null}
        {viewState === 'ready' && visibleInvitations.length > 0 ? (
          <table className="manage-candidates__table">
            <thead>
              <tr>
                <th scope="col">Candidate</th>
                <th scope="col">Group</th>
                <th scope="col">Status</th>
                <th scope="col">Expires</th>
                <th scope="col">Delivery</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {visibleInvitations.map((invitation) => (
                <tr key={invitation.id}>
                  <td>{invitation.candidate_email}</td>
                  <td>{invitation.group_label || '—'}</td>
                  <td>{invitation.status}</td>
                  <td>{formatTimestamp(invitation.expires_at)}</td>
                  <td>{invitation.delivery_state}</td>
                  <td className="manage-candidates__actions">
                    {sessionTokens[invitation.id] ? (
                      <Button
                        variant="secondary"
                        onClick={() => void handleCopy(invitation)}
                      >
                        Copy link
                      </Button>
                    ) : null}
                    {invitation.status === 'invited' ? (
                      <>
                        <Button
                          variant="secondary"
                          disabled={busyAction === `remind:${invitation.id}`}
                          onClick={() => void handleRemind(invitation)}
                        >
                          Remind
                        </Button>
                        <Button
                          variant="secondary"
                          disabled={busyAction === `resend:${invitation.id}`}
                          onClick={() => void handleResend(invitation)}
                        >
                          Resend
                        </Button>
                        <Button
                          variant="secondary"
                          disabled={busyAction === `revoke:${invitation.id}`}
                          onClick={() => void handleRevoke(invitation)}
                        >
                          Revoke
                        </Button>
                      </>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
      </Card>
    </div>
  )
}
