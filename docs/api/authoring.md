# Assessment authoring API (CAST-54)

Versioned routes under `/api/v1/authoring`. All routes are tenant-scoped by
the `organization_id` path segment and require an authenticated session with
an active `recruiter` membership; unauthenticated callers receive 401
`authentication_required` and unauthorized callers receive 403
`membership_required`. Mutating routes also enforce the shared-origin CSRF
check (403 `csrf_rejected`). Errors use the normalized envelope from
`docs/api/conventions.md`.

Publication and immutable versioning are owned by CAST-40 and are not
exposed here; this ticket never mutates released assessment content.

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
