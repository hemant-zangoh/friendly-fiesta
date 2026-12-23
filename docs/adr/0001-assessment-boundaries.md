# 0001 — Assessment boundaries: tenant identity, storage, and cross-domain contracts

- Status: Proposed (pending product review sign-off)
- Date: 2026-12-23
- Ticket: CAST-21
- Deciders: Interview OS product and engineering leads
- Related: [architecture.md](../architecture.md),
  [api/assessment-sessions.md](../api/assessment-sessions.md)

## Context

The checkout contained no architecture decisions when this ticket started;
the saved handoff referenced ADRs that were never present locally
(see [tickets.md](../tickets.md)). Interview OS must define boundary rules
before feature tickets build on them, because later slices (identity &
membership, assessment sessions, CAST-25 feature work, CAST-39 contract
ownership) depend on a stable domain map and trust model.

The approved scope excludes unapproved adjacent product features, unrelated
Plane projects, and provider-specific commitments not required by the CAST
contract. This ADR therefore stays provider-neutral.

## Decisions

### D1. Tenant identity: every record is tenant-scoped

- Every persistent record carries a tenant identifier; a record never
  crosses tenants.
- Authentication establishes the acting user; authorization is evaluated
  per request against the tenant and the user's role.
- Candidates access resources through invitation-bound tokens rather than
  standing membership; tokens are single-use, time-bounded, and bound to
  one released version and one invitee.
- Consequence: the identity & membership vertical slice must ship
  tenant-scoped authorization tests before feature slices land.

### D2. Deployment storage: one logical store per tenant, versioned content

- Storage is a single logical datastore shared by all domains; domains
  own their tables/collections and never read another domain's storage
  directly.
- Assessment content is stored as immutable released versions. An edit
  creates a new version; in-flight attempts stay bound to the version they
  started from.
- The physical provider (database engine, hosting) is an implementation
  choice for later tickets and is not committed to here.
- Consequence: invitation-to-attempt flows remain reproducible even when
  content changes mid-cycle.

### D3. Cross-domain contracts: frozen interface documents with a single owner

- Cross-domain interaction happens only through documented contracts.
  The assessment-sessions contract (invitation, released-version, attempt,
  draft) is specified in
  [api/assessment-sessions.md](../api/assessment-sessions.md) and frozen
  before CAST-25 starts.
- CAST-39 owns the assessment-sessions interface; every consumer links to
  the document instead of duplicating schemas.
- Earlier tickets may verify contracts with typed fixtures; integration
  evidence is deferred to CAST-55.
- Breaking changes require a new ADR and updated consumer links.

## Consequences

- Positive: clear ownership, tenant isolation enforced at the boundary,
  reproducible attempts, and a single source of truth for the shared
  contract.
- Cost: every cross-domain change must update the contract document and
  every consumer link.
- Risks: contract drift is mitigated by CAST-39 ownership; tenant leakage
  is mitigated by required authorization tests in the next slice.

## Alternatives considered

- Per-domain databases: rejected for the first delivery as premature;
  domains still isolate storage logically (D2).
- Mutable live assessments with attempt migrations: rejected because it
  breaks reproducibility of in-flight attempts.
- Implicit cross-domain reads for convenience: rejected; it erodes the
  boundary this ADR establishes.

## Review checklist

- [x] Tenant identity rules defined (D1)
- [x] Storage and versioning boundaries defined (D2)
- [x] Cross-domain contract ownership defined (D3)
- [x] Risks and consequences recorded
- [ ] Product review sign-off (open)
