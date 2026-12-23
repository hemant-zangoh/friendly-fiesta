# Assessment sessions — shared contract (invitation → released-version → attempt → draft)

- Status: first-pass draft, **pending product approval** (field-level
  schemas were not specified in the ticket notes; this draft is consistent
  with them and must be approved before CAST-25 starts).
- Owner: CAST-39 owns this interface. Every consumer links here instead of
  duplicating schemas.
- Frozen before: CAST-25. Integration evidence deferred to: CAST-55.
- Related: [architecture.md](../architecture.md),
  [adr/0001-assessment-boundaries.md](../adr/0001-assessment-boundaries.md)

## 1. Resource model

All resources are tenant-scoped. IDs are opaque strings. Timestamps are
UTC ISO-8601.

### ReleasedVersion

Immutable assessment content published by a recruiter.

| Field | Type | Notes |
|---|---|---|
| `id` | string | Unique within tenant |
| `assessment_id` | string | Parent assessment |
| `version` | integer | Monotonically increasing per assessment |
| `status` | enum | `draft` \| `released` \| `archived` |
| `released_at` | datetime? | Set when status becomes `released` |

### Invitation

A tokenized invite binding one candidate to one released version.

| Field | Type | Notes |
|---|---|---|
| `id` | string | |
| `released_version_id` | string | Immutable binding |
| `invitee_email` | string | Candidate contact |
| `token` | string | Single-use, time-bounded, opaque |
| `expires_at` | datetime | After expiry the invitation is `expired` |
| `status` | enum | `pending` \| `accepted` \| `expired` \| `revoked` |

### Attempt

One candidate's run of a released version, created from an accepted
invitation.

| Field | Type | Notes |
|---|---|---|
| `id` | string | |
| `invitation_id` | string | One attempt per accepted invitation |
| `released_version_id` | string | Copy of the invitation binding |
| `status` | enum | `in_progress` \| `submitted` \| `expired` |
| `started_at` / `submitted_at` | datetime? | Lifecycle timestamps |

### Draft

Candidate progress saved while an attempt is `in_progress`.

| Field | Type | Notes |
|---|---|---|
| `attempt_id` | string | One live draft per attempt |
| `payload` | opaque | Versioned answer content |
| `updated_at` | datetime | Last save |

## 2. Endpoints (first pass — pending product approval)

Recruiter (tenant-scoped, authenticated):

| Method & path | Purpose |
|---|---|
| `POST /tenants/{tenant}/released-versions/{id}/release` | Release a draft version |
| `POST /tenants/{tenant}/invitations` | Create an invitation for a released version |
| `POST /tenants/{tenant}/invitations/{id}/revoke` | Revoke a pending invitation |
| `GET /tenants/{tenant}/attempts/{id}` | Read an attempt and its receipt state |

Candidate (invitation-token or attempt-session scoped):

| Method & path | Purpose |
|---|---|
| `POST /invitations/{token}/accept` | Accept invitation, create attempt |
| `GET /attempts/{id}` | Resume attempt metadata |
| `PUT /attempts/{id}/draft` | Save draft progress |
| `POST /attempts/{id}/submit` | Submit attempt, produce receipt |

## 3. Status and lifecycle rules

- Invitation: `pending → accepted | expired | revoked`. `accepted` is
  terminal and creates at most one attempt.
- Attempt: `in_progress → submitted | expired`. `submitted` is terminal;
  drafts are read-only afterwards.
- ReleasedVersion: `draft → released → archived`. `released` is immutable
  (ADR 0001, D2); edits create a new version.
- Draft saves are last-write-wins per attempt.

## 4. Error contract

All errors share one envelope:

```json
{ "error": { "code": "string", "message": "string", "details": {} } }
```

| Code | HTTP | When |
|---|---|---|
| `unauthenticated` | 401 | Missing or invalid session/token |
| `forbidden` | 403 | Authenticated but not allowed (incl. cross-tenant) |
| `not_found` | 404 | Resource does not exist in the caller's tenant |
| `invitation_expired` | 410 | Token past `expires_at` or already used |
| `attempt_not_open` | 409 | Draft/submit on a non-`in_progress` attempt |
| `version_immutable` | 409 | Write attempted against a released version |
| `validation_failed` | 422 | Request body or state precondition failed |

## 5. Ownership contract

| Resource | Read | Write/Mutate |
|---|---|---|
| ReleasedVersion | Tenant members with assess role | Recruiter owner only, while `draft` |
| Invitation | Tenant members with assess role | Recruiter owner (create/revoke) |
| Attempt | Recruiter owner; candidate via own token | Candidate via own attempt session only |
| Draft | Candidate via own attempt session | Candidate via own attempt session only |

Rules: cross-tenant access always fails with `forbidden` (or `not_found`
where existence must stay hidden). Candidates never receive standing
membership; access is token-bound. All rules fail closed.

## 6. Consumers and verification

- Consumers must link to this document; no schema duplication.
- Until CAST-55 integration evidence exists, earlier tickets verify against
  typed fixtures derived from this document.
- Known gap: no API toolchain, fixtures, or tests exist in this checkout
  yet; see [tickets.md](../tickets.md).
