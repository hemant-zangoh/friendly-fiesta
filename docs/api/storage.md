# Storage and tenant schema

## Purpose

This document records the CAST-23 tenant-aware foundation schema, the
controlled migration path, and the recovery runbook. It is based on the
CAST-21 architecture contract (`docs/architecture.md`), the assessment
boundaries ADR (`docs/adr/0001-assessment-boundaries.md`), and the Plane
CAST-23 acceptance criteria. No ERD or design export was supplied for this
ticket; the diagram below is derived from those approved inputs.

## Entity groups and ERD

Foundation tables (migration `0001_cast_foundation.sql`):

| Group | Tables | Notes |
| --- | --- | --- |
| Tenants | `organizations` | Global root; `id`, `slug` unique. |
| Identity | `users` | Global identities; tenant binding happens through memberships. |
| Roles | `roles` | Tenant-scoped role catalog with JSON permissions. |
| Membership | `memberships` | `(organization_id, user_id, role_id)` unique; role must belong to the same tenant. |
| Assessments | `assessments`, `assessment_versions` | Versioned assessments; versions are immutable content snapshots. |
| Questions | `questions` | Ordered within one assessment version. |
| Sessions | `sessions` | Candidate attempt state; `invitation_id` is an unresolved lifecycle reference without a foreign key until a later ticket defines invitations. |
| Answers | `answers` | One answer per session/question. |
| Submissions | `submissions` | One submission per session. |
| Reviews | `reviews` | Reviewer outcomes on submissions. |
| Checks | `checks` | Integrity/validity check outcomes per session. |
| Audit | `audit_events` | Actor, subject, action, outcome, timestamp. |
| AI artifacts | `ai_artifacts` | Status defaults to `blocked_pending_approval` (threat model PD-1); provider use stays blocked until approved. |

Authentication state (migration `0002_cast_auth.sql`):

| Group | Tables | Notes |
| --- | --- | --- |
| Credentials | `auth_credentials` | One password hash and verification state per global user. |
| Verification | `auth_email_verifications` | Hashed single-use tokens with a 24-hour expiry. |
| Sessions | `auth_sessions` | Hashed opaque browser sessions with an eight-hour expiry. |
| Recovery | `auth_password_resets` | Hashed single-use tokens with a 30-minute expiry. |
| Throttling | `auth_throttle_events` | Hashed subject identifiers for recovery attempts. |
| Account audit | `auth_audit_events` | Account lifecycle events that have no tenant scope. |

The `0002` down migration removes only these authentication tables and their
data. It preserves foundation organizations, users, roles, memberships,
assessments, assessment sessions, and tenant `audit_events`.

Relationship shape (composite references only):

```text
organizations 1---* memberships *---1 users
organizations 1---* roles
memberships *---1 roles (same tenant)
assessments 1---* assessment_versions 1---* questions
assessment_versions 1---* sessions *---1 users (candidate)
sessions 1---* answers *---1 questions
sessions 1---1 submissions 1---* reviews
sessions 1---* checks
sessions 1---* ai_artifacts (nullable)
organizations 1---* audit_events
```

## Tenant isolation rules

- Every tenant-owned table carries `organization_id` and is keyed
  `(organization_id, id)`.
- All cross-table references are composite foreign keys
  `(organization_id, parent_id) -> parent(organization_id, id)`, so a row
  can never reference a parent in another tenant. The database enforces
  this; tests in `backend/tests/test_tenant_isolation.py` verify it.
- Every read and write path must filter by `organization_id` first
  (threat model TB-6). Application ownership checks remain mandatory on
  top of the schema.
- Access policies are enforced at these layers today: composite foreign
  keys, unique constraints, and the SQLite development adapter. Live
  PostgreSQL row-level security and RLS-owning roles are deferred to a
  later approved migration.

## Migration ordering and engines

- Chain: `0001_cast_foundation.sql`, then `0002_cast_auth.sql`, with
  matching `.down.sql` files. Later schema migrations belong to the consuming
  domains and must number after this chain.
- The DDL is deliberately portable (TEXT identifiers, ISO 8601 UTC
  timestamp text) so the same file applies to disposable PostgreSQL and
  the SQLite development adapter. PostgreSQL-native types, row-level
  security, and partitioning are later-migration decisions.
- `backend/app/core/database.py` is the development entry point: SQLite
  with `PRAGMA foreign_keys = ON`, explicit transaction boundaries, and a
  production guard that refuses to serve production storage. Production
  PostgreSQL connection wiring is deferred to a later approved ticket.

## Recovery runbook

1. Before any staging migration: take a representative backup
   (`pg_dump -Fc`), and confirm restore into a disposable database.
2. Apply up on the disposable database with
   `psql "$PG_URL" -v ON_ERROR_STOP=1 -f backend/migrations/postgres/0001_cast_foundation.sql`.
3. Apply down with the `.down.sql` file and confirm the schema is empty.
4. Rehearse application rollback (previous release binary/config) with
   representative data before enabling production storage.
5. Data transfer between engines is a separate decision with a named
   owner, rehearsal, and recovery plan; it is out of scope for CAST-23.

## Open decisions

- `sessions.invitation_id` binding and invitation lifecycle (CAST-21
  open decision); stored without a foreign key until resolved.
- PostgreSQL RLS roles and policies for production storage.
- Retention rules for audit events and AI artifacts (threat model T-09).
- Native PostgreSQL type and partitioning strategy.
