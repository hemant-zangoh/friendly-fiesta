# Interview OS delivery contract

## Ticket sequence

This file records the CAST-21 delivery state and the handoff boundary for the next approved ticket. It is not a replacement for Plane and does not claim completed runtime work.

| Ticket | Title | State | Acceptance evidence |
| --- | --- | --- | --- |
| CAST-1 | Epic scope and prerequisites | Open | Requires CAST-21 and CAST-44 acceptance evidence before closure. |
| CAST-21 | Establish product architecture and delivery contract | Documentation implemented; pending user review and PR approval | Four approved documents created and verified in the isolated repository. |
| CAST-44 | Commit workflow diagrams + tickets board | Documentation implemented; pending user review and PR approval | Workflow diagrams and board update created and verified in the isolated repository. |
| CAST-30 | Build CAST design system and responsive application shell | Slice 2 Docker Compose implemented; verification recorded separately | Compose delivery adds persistent SQLite storage, backend readiness, and same-origin API proxying. |
| CAST-30 | Build CAST design system and responsive application shell — Slice 3 | Implementation ready; verification blocked by unavailable dependencies | Isolated Chromium and axe harness added; dependency installation and all runtime gates remain pending in this environment. |

## CAST-1 dependency

CAST-1 remains open until both CAST-21 and CAST-44 have acceptance evidence. This ticket provides architecture and delivery-contract evidence only; it does not close CAST-1.

Required CAST-1 inputs for later tickets:

- Epic scope and prerequisite boundaries.
- Confirmation that historical Meetily-Test evidence does not describe the empty isolated repository.
- Any terminology or lifecycle constraints that later tickets must preserve.

The full 54-item Plane export was not available in this checkout. The supplied CAST-21 brief is the source for this implementation.

## CAST-21 scope

Approved files:

- `docs/architecture.md`
- `docs/tickets.md`
- `docs/adr/0001-assessment-boundaries.md`
- `docs/api/assessment-sessions.md`

The ticket is documentation-only. It must not add runtime code, tests, migrations, deployment material, README edits, Mermaid diagrams, or provider-specific commitments.

## CAST-21 acceptance criteria

- Product context, user flows, domain boundaries, trust model, architecture decisions, NFRs, risks, and handoff conventions are defined.
- Invitation, release, attempt, and draft interfaces are specified at contract level.
- Unsettled behavior is labeled as an open decision and is not treated as implementation-ready.
- CAST-1 remains open until CAST-21 and CAST-44 both have acceptance evidence.
- All four documents, their links, scope, and the per-file 500-line cap are verified.

## CAST-21 verification

Run these checks from the repository root:

```sh
git status --short
find docs -maxdepth 3 -type f | sort
wc -l docs/architecture.md docs/tickets.md docs/adr/0001-assessment-boundaries.md docs/api/assessment-sessions.md
rg -n '^```mermaid' docs || true
```

Expected result:

- Only the four approved document files are new.
- `README.md` is unchanged.
- Each document is below 500 lines.
- No Mermaid blocks are present.
- Internal links resolve to the approved files.

## CAST-21 limitations

- No Figma or design export is required for CAST-21, and none was supplied.
- The full 54-item Plane export is unavailable; downstream contracts may refine terminology.
- Historical Done evidence and paths from another workspace are not implementation evidence.
- Runtime behavior, infrastructure, and product lifecycle details remain open decisions.

## CAST-44 handoff

CAST-44 must be planned separately after this ticket is reviewed. Its plan must state exact files, expected diff sizes, risks, and verification steps, then wait for explicit approval.

Before planning CAST-44, attach or export:

1. CAST-44 complete notes and description.
2. Any CAST-1 notes that affect CAST-44 prerequisites.
3. Any design export required by CAST-44, if present.

Do not implement CAST-44 based on assumptions from this ticket.

## CAST-44 scope

Approved files:

- [`docs/workflows/interview-os.md`](workflows/interview-os.md) (created)
- `docs/tickets.md` (this file)

Plane tracker: <https://i.zangoh.com/plane/zangoh/projects/ce51dab5-1de9-4132-98ab-a7df86606770/issues/>

## CAST-44 acceptance criteria

- Recruiter release-to-review and candidate entry-to-receipt Mermaid diagrams document actual product state transitions and execution order.
- Diagrams match the flows in `architecture.md`, the boundaries in the assessment ADR, and the state expectations in `api/assessment-sessions.md`.
- Unsettled behavior remains labeled as an open decision; no rules are invented.
- This board links the workflow document and the Plane tracker.
- Each file stays below the 500-line cap.

## CAST-44 verification

Run these checks from the repository root:

```sh
git status --short
wc -l docs/workflows/interview-os.md docs/tickets.md
rg -n '```mermaid' docs/workflows/interview-os.md
rg -n 'workflows/interview-os.md' docs/tickets.md
```

Expected result: only the two approved files change; `README.md` is untouched; both files are
below 500 lines; both Mermaid diagrams are present; board links resolve. The runtime gates
(pytest, TypeScript, Vitest, Playwright/axe, production build) cannot run because this
checkout contains no `backend/` or `frontend/`; this is recorded as a known gap.

## CAST-44 handoff

CAST-44 is documentation-only. Next ticket: CAST-16. Do not treat historical Done evidence or
paths from another workspace as evidence for this repository. Commit and PR steps require an
explicit go-ahead; nothing remote changes without it.

## CAST-30 handoff

CAST-30 / CAST-PLAN-02 builds the frontend from scratch in this repository (no prior scaffold
existed here): React 19 + TypeScript + Vite under `frontend/`, shared tokens and accessible
primitives in `frontend/src/shared/`, and the responsive recruiter shell in
`frontend/src/features/recruiter/`. Token values are provisional: the four Figma PNG exports
and the visual audit were not supplied, so pixel parity is recorded as pending in
`docs/design-system/cast-design-system.md`. No commit, push, or PR happens without explicit
go-ahead.

## CAST-24 handoff

CAST-24 / CAST-PLAN-03 implements the isolated-repository backend slice for
workspace authentication and password recovery. It does not implement the
CAST-53 browser journey, local demo seeding, launcher behavior, frontend sign-in
screens, PostgreSQL runtime wiring, or production email delivery.

Approved runtime files:

- `backend/app/core/auth.py`
- `backend/app/core/config.py`
- `backend/app/core/database.py`
- `backend/app/core/deps.py`
- `backend/app/domains/auth/credentials/service.py`
- `backend/app/domains/auth/ports.py`
- `backend/app/domains/auth/recovery/service.py`
- `backend/app/domains/auth/router.py`
- `backend/app/domains/auth/schemas.py`
- `backend/app/domains/auth/sessions/service.py`
- `backend/app/main.py`
- `backend/migrations/postgres/0002_cast_auth.sql`
- `backend/migrations/postgres/0002_cast_auth.down.sql`
- `backend/requirements.txt`
- `backend/tests/test_auth.py`
- `.env.example`
- `compose.yaml`
- `docs/api/auth.md`
- `docs/api/conventions.md`
- `docs/api/storage.md`
- `docs/tickets.md`

The implementation uses opaque hashed server-side sessions, an
`HttpOnly` / `SameSite=Lax` cookie, exact-origin CSRF checks, server-derived
memberships and roles, eight-hour sessions, 24-hour verification tokens, and
30-minute single-use recovery tokens. Registration never creates a workspace
membership. Password reset revokes all account sessions.

### CAST-24 verification status

Completed in this environment:

```sh
python -m py_compile   backend/app/core/config.py   backend/app/core/auth.py   backend/app/core/deps.py   backend/app/core/database.py   backend/app/main.py   backend/app/domains/auth/ports.py   backend/app/domains/auth/schemas.py   backend/app/domains/auth/credentials/service.py   backend/app/domains/auth/sessions/service.py   backend/app/domains/auth/recovery/service.py   backend/app/domains/auth/router.py   backend/tests/test_auth.py
# PASS

python - <<'CHECK_PY'
# Stdlib-only migration ledger and production configuration assertions:
# 0001 -> 0002 upgrade, repeat startup, additive 0002 rollback, full
# up/down/up, and production Secure-cookie / fixture-identity defaults.
CHECK_PY
# PASS: stdlib migration ledger and production config checks
```

Blocked in this environment:

```sh
python -m pytest backend/tests/test_auth.py
# BLOCKED: /usr/local/bin/python has no pytest module

python -m pytest
# BLOCKED by the same missing backend dependencies

cd frontend && npx tsc -b && npm run test && npm run test:e2e && npm run build
# BLOCKED: frontend/node_modules is absent; dependency installation was not
# approved in this execution
```

The local dependency installation request was declined, so the focused auth
suite, complete backend suite, TypeScript, Vitest, Playwright/axe, production
build, OpenAPI runtime validation, and browser behavior remain unverified.
No demo login or first-usable-stack claim is made.

### CAST-24 limitations and blockers

1. Production storage still uses the SQLite development adapter guard; the
   PostgreSQL runtime must be wired and verified before rollout.
2. No production email provider or delivery contract is approved. The mail port
   is injectable and tests use an in-memory capture adapter.
3. Workspace membership creation remains an explicitly authorized lifecycle
   operation. This ticket only reads and enforces existing membership records.
4. The five authentication design exports belong to CAST-53 and are not used
   by this backend-only slice.
5. The local demo seed has no approved owner or file plan.

Rollback: reverse the `0002_cast_auth` ledger entry with its down migration,
which removes only authentication-owned tables and data, then revert the
application and configuration changes. Foundation users, organizations,
memberships, roles, assessments, and tenant audit events are preserved.

## Change control

- Update these documents only when an approved ticket changes the contract.
- Keep unresolved product behavior in open-decision sections.
- Preserve the 500-line-per-file limit and the approved scope boundaries.
