# Assessment authoring API (CAST-54)

Versioned routes under `/api/v1/authoring`. All routes are tenant-scoped by
the `organization_id` path segment and require an authenticated session with
an active `recruiter` membership; unauthenticated callers receive 401
`authentication_required` and unauthorized callers receive 403
`membership_required`. Mutating routes also enforce the shared-origin CSRF
check (403 `csrf_rejected`). Errors use the normalized envelope from
`docs/api/conventions.md`.

Publication and immutable versioning are owned by CAST-40 and are
documented in the Release lifecycle section below; the draft routes here
never mutate released assessment content.

## Drafts

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/{organization_id}/drafts` | Create a draft (201). |
| GET | `/{organization_id}/drafts` | List workspace drafts, newest first. |
| GET | `/{organization_id}/drafts/{draft_id}` | Draft details with ordered questions and totals. |
| PUT | `/{organization_id}/drafts/{draft_id}` | Update details; requires the current `revision`. |
| DELETE | `/{organization_id}/drafts/{draft_id}` | Delete draft and authored content (204). |
| GET | `/{organization_id}/drafts/{draft_id}/snapshot` | Validated read-only snapshot for the CAST-40 release handoff. |

Draft writes are optimistic: a `revision` mismatch returns 409
`stale_draft_revision`. A score threshold above the total question points is
rejected with 422 `validation_error` (409 on the snapshot when a draft became
inconsistent).

## Question bank

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/{organization_id}/drafts/{draft_id}/questions` | Append a question (201); position is assigned server-side. |
| PUT | `/{organization_id}/drafts/{draft_id}/questions/{question_id}` | Partial update incl. rubric and AI policy. |
| DELETE | `/{organization_id}/drafts/{draft_id}/questions/{question_id}` | Delete and renumber atomically (204). |
| PUT | `/{organization_id}/drafts/{draft_id}/questions/order` | Reorder with the full stable id list. |

Rules enforced by the backend:

- Question types are closed: `short_text`, `long_text`, `numeric`,
  `multiple_choice`, `rubric`; anything else is 422.
- Positions are contiguous `1..n` with no ties; reorder accepts only the
  complete id set of the draft, applied atomically. Question ids are stable
  UUIDs preserved across reorder.
- `points_max` is an integer `0..1000`; rubric level maxima cannot exceed the
  question's `points_max` (422 otherwise). A rubric level with a null
  description is explicitly unfilled and stays visible in the UI.

## Snapshot contract (CAST-40 handoff)

`GET .../snapshot` returns `draft_id`, `revision`, ordered `questions` with
rubrics, `total_points`, and draft details. It is read-only and validated;
CAST-40 consumes it as the released-snapshot input.

## Release lifecycle (CAST-40)

Released assessments live in the foundation `assessments` and
`assessment_versions` tables (migration 0001); additive lifecycle columns
(`draft_id`, `scheduled_at`, `ended_at`) arrive with migration 0004.
Publishing consumes the draft's current `revision` and writes one immutable
version in the same transaction; released content is never mutated.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/{organization_id}/drafts/{draft_id}/publish` | Validate, revision-check, snapshot, and publish (200). |
| POST | `/{organization_id}/assessments/{assessment_id}/end` | End a release irreversibly (200). |
| GET | `/{organization_id}/assessments` | Bounded list of releases; `status`, `limit`, `cursor`. |
| GET | `/{organization_id}/assessments/{assessment_id}` | Release detail with the current version snapshot. |

All routes reuse the authoring guard: 401 `authentication_required`, 403
`membership_required` for non-recruiter or cross-tenant callers, and 403
`csrf_rejected` on mutating routes without the trusted `Origin`.

### Publish preconditions

A draft is published only when all of the following hold; otherwise nothing
is written and the failure is auditable through the error envelope:

- The draft exists (404 `not_found`) and the snapshot validation from the
  table above passes (score threshold within total points).
- The draft has at least one question with contiguous positions `1..n`
  (409 `validation_error` otherwise).
- The supplied `revision` equals the draft's current revision; publishing
  increments it, so a stale publisher receives 409 `stale_draft_revision`
  and cannot double-publish (409 `stale_draft_revision`).
- `scheduled_at`, when set, is an ISO-8601 timestamp with a timezone offset
  that lies in the future (422 `validation_error` for a naive or malformed
  value, 409 `validation_error` for a past time). All timestamps are stored
  and compared in UTC.

### Statuses and scheduling

`status` is one of `scheduled`, `published`, or `ended`. Publishing a draft
whose `scheduled_at` is in the future creates a `scheduled` release; there is
no background worker, so scheduled releases are evaluated lazily on the next
list/detail read and flip to `published` once their time arrives (audited as
`assessment.auto_publish`). `ended` is terminal for that lifecycle state:
ending twice returns 409 `release_conflict`.

### Immutability, versions, and recovery

Each publish appends `assessment_versions` row
(`version_number = current_version + 1`) whose `content` is the validated
snapshot JSON (draft id, revision, details, ordered questions with rubrics,
and totals). Earlier versions are never rewritten. Corrections therefore
follow one path: edit the draft (a new draft revision), then publish again to
create the next immutable version. Publishing an ended assessment revives it
with a fresh version and clears `ended_at`; this is the forward recovery path
for an incorrect configuration.

Candidate attempts pin a release by `(assessment id, version_number)` at
attempt start; ending a release only stops new attempts. Attempt tables and
pin enforcement land with CAST-29, which must adopt this contract.

### Audit

Every transition writes one `audit_events` row (subject type `assessment`)
with the acting recruiter, outcome `success`, and UTC timestamp:
`assessment.publish`, `assessment.schedule`, `assessment.auto_publish`, and
`assessment.end`. Rejected publishes write no audit row and no release data.
