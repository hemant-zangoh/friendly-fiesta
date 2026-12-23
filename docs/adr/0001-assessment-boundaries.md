# ADR 0001: Assessment boundaries

## Status

Accepted for the CAST-21 planning contract. This ADR is documentation-only and does not authorize runtime implementation.

## Context

Interview OS needs stable boundaries before the first runnable milestone and before later assessment tickets refine behavior. The isolated repository is empty, so historical evidence from another workspace cannot be reused as architecture evidence.

The approved CAST-21 scope requires product context, flows, module boundaries, trust model, NFRs, dependencies, risks, handoff, and explicit open decisions. The first runnable milestone later covers clean startup, seeded recruiter and candidate sign-in, roles, logout, and restart.

## Decision

Model assessment work as four related but separate concepts: invitation, release, attempt, and draft. Each concept has its own ownership, lifecycle, and authorization expectations. They must not be merged into a single unspecified session object.

### Invitation boundary

An invitation represents recruiter intent to involve a candidate in an assessment context.

Responsibilities:

- Record the candidate and assessment context.
- Establish the controlled candidate entry point.
- Support validation before assessment content becomes visible.
- Keep delivery and expiration behavior separate from attempt execution.

Constraints:

- Invitation creation requires an authorized recruiter action.
- Invitation references or tokens are secrets and must not be logged.
- Expiration, revocation, duplicate use, and invalid-token behavior are open decisions unless a later ticket defines them.

### Release boundary

A release makes an invited assessment available to a candidate under a specific assessment context.

Responsibilities:

- Connect a valid invitation to visible assessment content.
- Bind the release to the intended candidate and assessment context.
- Provide the authorization basis for candidate access.

Constraints:

- Release creation requires an authorized recruiter action.
- Release content must not be exposed before invitation and release validation succeed.
- Replacement, unpublishing, and re-release behavior are open decisions.

### Attempt boundary

An attempt represents a candidate’s execution within a released assessment.

Responsibilities:

- Bind the candidate to a release and allowed assessment content.
- Record attempt ownership and state transitions.
- Preserve evidence needed for review and delivery verification.

Constraints:

- Attempts must not cross candidate, release, or tenant boundaries.
- Start, continue, pause, submit, and failure behavior must be defined before implementation.
- Evaluation and scoring are separate concerns and are not specified by CAST-21.

### Draft boundary

A draft represents preserved incomplete work when the product permits it.

Responsibilities:

- Keep incomplete work separate from submitted attempt data.
- Record draft ownership and editability.
- Support later promotion or deletion decisions without redefining submission semantics.

Constraints:

- Draft access must enforce the same ownership and tenant boundaries as attempts.
- Retention, promotion, deletion, and conflict resolution are open decisions.
- Draft fields must not be treated as implementation-ready until approved.

## Cross-boundary rules

- Every operation must establish actor identity, role, and tenant or workspace boundary.
- Every read and mutation must enforce ownership and authorization.
- Cross-boundary references must use identifiers and validated context, not privileged internal state.
- Secrets, personal data, and internal error details must not leak into responses or logs.
- State transitions must be explicit and reviewable.

## Consequences

Positive:

- Later tickets can refine lifecycle behavior without redefining core ownership.
- Security and tenant-isolation tests have clear boundaries.
- Product uncertainty remains visible instead of becoming accidental implementation.

Costs:

- Some workflows require additional tickets to settle open decisions.
- Implementation cannot begin from speculative interface fields.

## Open decisions

- Invitation expiration and revocation.
- Release replacement and re-release.
- Attempt pause, resume, and submission rules.
- Draft retention, promotion, and deletion.
- Notification channels and retries.
- Scoring, evaluation, and review workflow.
- Storage, queue, and deployment technology.

## Related documents

- [Product architecture](../architecture.md)
- [Delivery contract](../tickets.md)
- [Assessment session interfaces](../api/assessment-sessions.md)
