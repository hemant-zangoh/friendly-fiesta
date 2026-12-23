# REST API conventions

## Document control

- Ticket: CAST-22 / CAST-PLAN-05 (versioned REST API foundation)
- Repository: `hemant-zangoh/friendly-fiesta`
- Status: approved contract for the isolated repository
- Source of truth: Plane project `ce51dab5-1de9-4132-98ab-a7df86606770`, work item CAST-22
- Design exports: none required for this NON_UI ticket; none supplied

This document specifies the API rules that every feature ticket must follow.
It refines, and does not replace, the contract-level interfaces in
[assessment-sessions.md](assessment-sessions.md).

## Versioning

- All routes live under the `/api/v1` prefix. Breaking changes require a new
  version prefix; non-breaking additions may land inside `v1`.
- The OpenAPI document at `/openapi.json` is generated from the running app
  and is the machine-readable contract. Every released route must appear in it.
- The current reference routes are `GET /api/v1/health/live`,
  `GET /api/v1/health/ready`, and `GET /api/v1/samples` (a bounded pagination
  reference over fixed identifiers, not a product resource).

## Request correlation

- Every response carries an `X-Request-ID` header.
- Clients may supply `X-Request-ID`; the server echoes it unchanged. Otherwise
  the server generates an opaque identifier.
- Every error envelope includes the same `request_id` value so support can
  correlate a failed call with server-side logs.

## Error envelope

All non-2xx responses use one envelope, implemented in
`backend/app/core/errors.py`:

```json
{
  "code": "validation_error",
  "message": "Request validation failed.",
  "details": [{"loc": ["query", "limit"], "type": "int_parsing", "msg": "..."}],
  "request_id": "..."
}
```

Rules:

- `code` is a stable machine-readable string; `message` is safe to display.
- `details` entries expose only location, type, and message. The offending
  input value is never echoed back, so secrets and PII cannot leak through
  validation errors.
- Unknown routes return `not_found` (404); wrong verbs return
  `method_not_allowed` (405); unexpected failures return a generic
  `internal_error` (500) with no stack trace.
- Feature tickets add domain codes (for example `invalid_cursor`) instead of
  inventing new envelope shapes.

## Bounded pagination

Implemented in `backend/app/core/pagination.py`:

- List endpoints accept `limit` and an optional opaque `cursor`.
- Page sizes are bounded: default 20, hard maximum 100; oversized limits are
  clamped, and limits below 1 are rejected as validation errors.
- Cursors are opaque tokens encoding the last returned row identifier. They
  must never be parsed by clients. Pages walk in a stable ascending order, so
  concurrent inserts cannot duplicate or skip rows within a page sequence.
- Responses return `items`, the effective `limit`, and `next_cursor`. A
  `null` `next_cursor` means the collection is exhausted.
- Invalid cursors return 400 with the `invalid_cursor` code.

## Idempotency

- Safe methods (`GET`, `HEAD`) must be side-effect free; repeating a request
  with the same parameters must return the same result.
- Unsafe methods (`POST`, `PATCH`, `PUT`, `DELETE`) introduced by feature
  tickets must accept an `Idempotency-Key` header. A repeated key with the
  same payload returns the original stored outcome instead of applying the
  operation twice.
- Key semantics (scope, retention, and conflict behavior on differing
  payloads for one key) are finalized by the first write-path ticket and must
  be recorded here when decided.
- For CAST-24 auth writes, domain replay controls are authoritative:
  registration is duplicate-safe; verification and recovery tokens are
  single-use; recovery is throttled; sign-in and sign-out intentionally rotate
  or revoke sessions rather than replaying a stored mutation.

## Authentication and authorization

CAST-24 exposes opaque server-side sessions through an `HttpOnly`,
`SameSite=Lax` cookie. Production and HTTPS deployments require `Secure`.
State-changing routes require an `Origin` header matching the exact configured
trusted origin; missing or untrusted origins are rejected. There is no CORS or
cross-origin credential support.

Organizations, memberships, roles, and permissions are derived only from
server-side records. Request fields cannot select a workspace or escalate a
role. The authenticated principal contract is documented in
[`auth.md`](auth.md).

## Health and readiness

- `GET /api/v1/health/live` proves the API process is serving requests.
- `GET /api/v1/health/ready` proves the storage adapter opens and the
  migration chain applies; it returns 503 with `service_unavailable` when the
  datastore is not usable.
- Launchers and deployment gates must poll readiness before serving traffic.
