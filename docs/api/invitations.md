# Candidate invitations API (CAST-29)

Versioned routes under `/api/v1/invitations`. Recruiter lifecycle routes are
tenant-scoped by the `organization_id` path segment and require an
authenticated session with an active `recruiter` membership; unauthenticated
callers receive 401 `authentication_required` and unauthorized callers
receive 403 `membership_required`. Mutating routes also enforce the
shared-origin CSRF check (403 `csrf_rejected`). Errors use the normalized
envelope from `docs/api/conventions.md`.

This document owns invitation issuance and lifecycle. Release publication
and immutability belong to CAST-40 (`docs/api/authoring.md`); attempts and
pin enforcement remain separate boundaries per
`docs/adr/0001-assessment-boundaries.md`.

## Routes

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/{organization_id}/invitations` | recruiter | Bounded list; optional `assessment_id` filter, `limit`, `cursor`. |
| POST | `/{organization_id}/invitations` | recruiter | Issue one invitation (201); returns the plaintext token once. |
| POST | `/{organization_id}/invitations/bulk` | recruiter | Issue up to 50 invitations with per-item results. |
| POST | `/{organization_id}/invitations/accept` | authenticated | Accept by token; bound to the verified account email. |
| POST | `/{organization_id}/invitations/{invitation_id}/resend` | recruiter | Rotate the token; returns the new token once. |
| POST | `/{organization_id}/invitations/{invitation_id}/remind` | recruiter | Record a reminder delivery intent; no rotation. |
| POST | `/{organization_id}/invitations/{invitation_id}/revoke` | recruiter | Revoke; the invitation can no longer be accepted. |

## Issuance contract

Every invitation is bound to its tenant, candidate email, and an immutable
release: the `assessment_id` plus the `release_version` pinned at issuance
(`assessments.current_version` at that moment). Later release versions do
not mutate issued invitations.

- `assessment_id` must reference a tenant-owned assessment; unknown ids
  return 404 `not_found` and ended releases return 409 `release_conflict`.
- `candidate_email` is normalized to lowercase and validated (422
  `validation_error` otherwise).
- `group_label` is an optional snapshot of the candidate's group context at
  issuance (max 120 characters); later membership changes do not rewrite it.
- `expires_at` is optional; naive, malformed, or past values are 422
  `validation_error`. Expiry is evaluated lazily; there is no background
  worker.
- Deduplication is unique per (tenant, assessment, candidate email): a
  duplicate single issuance returns 409 `invitation_conflict`.

Tokens are secrets. Only the SHA-256 hash is stored; the plaintext token is
returned exactly once (creation or resend) and never appears in list
responses, audit rows, or logs. Resend rotates the token, so the previous
token stops working; `token_rotations` counts rotations.

## Bulk semantics

`POST .../bulk` accepts 1–50 candidates and returns per-item results:

- `created` — invitation issued; the item carries its one-time `token`.
- `duplicate` — an invitation already exists for this release and email;
  nothing is re-issued.
- `failed` — invalid email or rejected input; `reason` carries the safe
  message.

Replaying the same bulk request is idempotent: previously created items come
back as duplicates, so retries never double-issue.

## Accept contract

`accept` requires an authenticated session. The token must resolve to an
invitation in the path workspace, the invitation must be `invited` and not
expired, the release must not be ended, and the signed-in account's email
must match the invited email (the invitation binds to the verified account
at accept time).

Unknown tokens, other-workspace tokens, revoked or expired invitations,
ended releases, and email mismatches all return one generic 410
`invitation_unavailable` with the same message, so no unrelated account data
is revealed. Accepting twice returns the same 410.

Revocation and expiry block starting or accepting attempts. An attempt that
already started is governed by the CAST-40 release `end` action; revoking an
invitation does not force-terminate a started session in this slice.

## Statuses and delivery state

`status` is one of `invited`, `accepted`, or `revoked`. `delivery_state` is
one of `pending`, `sent`, or `unavailable`. No email provider is wired in
this slice: every issuance-related action records a delivery intent and
leaves `delivery_state` at `pending`. Email receipt requires provider
evidence and is deliberately not claimed here; `sent`/`unavailable` are
reserved for the provider integration gate.

## Audit

Every successful action writes one `audit_events` row (subject type
`invitation`) with the acting recruiter and UTC timestamp:
`invitation.issue`, `invitation.resend`, `invitation.remind`,
`invitation.revoke`, and `invitation.accept`. Rejected actions write no
audit row and no invitation data.

## Verification notes

- `backend/tests/test_invitations.py` covers role boundaries, CSRF, expiry,
  rotation, bulk replay, cross-tenant safety, and the audit trail.
- The recruiter UI (`frontend/src/features/recruiter/ManageCandidates.tsx`)
  keeps issued tokens in component memory only; the copy action works for
  links issued or resent in the current session.
- Visual parity against the Plane PNG exports and visual audit is pending;
  those assets were not supplied with this ticket (see
  `docs/design-system/cast-design-system.md`).
