# Authentication and password recovery

## Purpose and boundary

This document defines the CAST-24 backend contract for registration, email
verification, sign-in, sign-out, the authenticated principal, and password
recovery. It is backend-only: CAST-53 owns the browser sign-in experience and
the local demo seed still requires an explicit owner and approved file plan.

Authentication state is account-level. Workspace access is derived only from
active `memberships`, `roles`, and `organizations` records. Registration never
creates a membership and never accepts an organization, role, permission, or
candidate-identity field.

## Transport and CSRF

- Sessions are opaque random tokens. The database stores only a SHA-256 hash.
- The browser receives `cast_session` with `HttpOnly`, `SameSite=Lax`, and
  `Path=/api`.
- Production and HTTPS deployments require the `Secure` cookie attribute.
- Local HTTP development may set `AUTH_COOKIE_SECURE=false`; this is the only
  documented exception and must not be used for a remote deployment.
- Every state-changing endpoint requires an `Origin` header that exactly
  matches `AUTH_TRUSTED_ORIGIN`. A missing or untrusted origin returns
  `403 csrf_rejected`.
- There is no CORS configuration and no cross-origin credential support.
- The frontend uses the existing same-origin Compose proxy at `/api`.

## Configuration

| Variable | Development default | Production rule |
| --- | --- | --- |
| `AUTH_TRUSTED_ORIGIN` | `http://localhost:8080` | Required exact public origin; no path or trailing slash. |
| `AUTH_COOKIE_SECURE` | `false` for local HTTP | Always forced to `true`. |
| `AUTH_ALLOW_FIXTURE_IDENTITY` | `false` | Always forced to `false` before token lookup. |

`SECRET_KEY` remains a general application secret. Session tokens are not
signed JWTs; they are resolved against server-side storage.

## Endpoints

All paths are relative to `/api/v1/auth`.

### `POST /register`

Request fields:

- `email`: normalized to lowercase.
- `display_name`: 1–120 characters.
- `password`: 12–128 characters; no composition requirement.

Additional fields are rejected. The endpoint creates a global user and password
credential but no workspace membership. Duplicate registration returns the same
generic `202` response and does not send a second verification message.

### `POST /verify`

Consumes a single-use email-verification token. The token expires 24 hours
after issuance. Replay or expiry returns the same `400 authentication_failed`
response. Verification does not create or imply workspace membership.

### `POST /sign-in`

Accepts verified-account email and password. Incorrect credentials and
unverified accounts return the same generic `401 authentication_failed`
response. A successful sign-in creates a new opaque session and revokes the
session presented by the current browser cookie. The eight-hour session TTL is
documented in the response.

### `POST /sign-out`

Requires an authenticated session and valid origin. It revokes only the current
session and clears the cookie. Other active sessions are not revoked.

### `GET /api/v1/auth/me`

Returns the actual authenticated contract used by CAST-53:

```json
{
  "user": {
    "id": "user-id",
    "email": "person@example.com",
    "display_name": "Person",
    "email_verified": true
  },
  "memberships": [
    {
      "organization_id": "org-id",
      "organization_name": "Organization",
      "role_id": "role-id",
      "role_name": "candidate",
      "permissions": ["assessment.read"]
    }
  ],
  "session": {
    "id": "session-id",
    "expires_at": "2026-12-23T12:00:00+00:00"
  }
}
```

There is no `candidate_id` field. A user without workspace membership receives
an empty `memberships` list and cannot pass a workspace membership dependency.

### `POST /forgot-password`

Accepts an email address and always returns the same generic `202` response.
For an existing active account, it creates a single-use recovery token that
expires 30 minutes after issuance and passes it only through the injected mail
port. Recovery is throttled to five attempts per email address per 15 minutes.
The API and application logs never return or log the token.

### `POST /reset-password`

Consumes a recovery token, sets a new 12–128 character password, and revokes
every active session for the account. Missing, replayed, and expired tokens
return the same `400 authentication_failed` response. There is no active
session cap in this ticket.

## Membership lifecycle

1. Registration creates an unaffiliated user and password credential.
2. Email verification proves control of the email address.
3. An explicitly authorized lifecycle operation must insert an active
   `memberships` record for a workspace and role.
4. Candidate invitation authority remains in the invitation lifecycle domain;
   this ticket does not implement or alter invitation acceptance.
5. Every protected workspace operation derives tenant and role from database
   records. Request bodies cannot select or escalate a role.

## Errors

| Code | Status | Meaning |
| --- | --- | --- |
| `validation_error` | 422 | Input contract failure; offending values are not echoed. |
| `csrf_rejected` | 403 | Missing or untrusted origin on a state-changing request. |
| `authentication_required` | 401 | Missing, expired, revoked, or invalid session. |
| `authentication_failed` | 400/401 | Generic credential or one-time-token failure. |
| `membership_required` | 403 | Active workspace membership or role is absent. |
| `development_identity_disabled` | 403 | Fixture identity was requested outside development. |
| `service_unavailable` | 503 | Mail delivery is not configured or available. |

All errors use the standard envelope from `docs/api/conventions.md`.

## Idempotency

Unsafe auth endpoints accept `Idempotency-Key` for client retries. Their domain
replay controls are authoritative: registration is duplicate-safe, verification
and recovery tokens are single-use, forgot-password is throttled, and
sign-in/sign-out intentionally rotate or revoke sessions rather than replaying a
stored mutation. Clients must not treat a repeated sign-in key as a request to
reuse an old session.

## Production prerequisites

Production rollout remains blocked until:

1. PostgreSQL runtime wiring replaces the SQLite development adapter.
2. A production email provider and delivery contract are approved and verified.
3. `AUTH_TRUSTED_ORIGIN` is the exact deployed HTTPS origin.
4. `AUTH_COOKIE_SECURE` is enforced and fixture identity remains disabled.
5. Migration `0002_cast_auth` is verified against a disposable PostgreSQL
   database.

Local SQLite behavior does not satisfy these production gates.

## Verification

Focused checks cover registration isolation, duplicate signup, membership
escalation, cross-tenant denial, CSRF rejection, session rotation and expiry,
logout revocation, recovery replay and expiry, throttling, token hashing,
production fixture rejection, OpenAPI shape, and migration replay. Full command
evidence is recorded in `docs/tickets.md`.
