# Interview OS product architecture

## Document control

- Ticket: CAST-21 / CAST-PLAN-01
- Repository: `hemant-zangoh/friendly-fiesta`
- Base branch: `main`
- Status: approved documentation-only architecture and delivery contract
- Source of truth: Plane project `ce51dab5-1de9-4132-98ab-a7df86606770`
- Design exports: none required for CAST-21; none supplied

This document defines the product architecture contract for the isolated repository. It does not describe shipped runtime behavior, and it must not be treated as implementation evidence for a previous workspace.

## Product context

Interview OS is an assessment product for recruiting teams and candidates. The first delivery sequence focuses on assessment sessions that can be invited, released, attempted, and preserved as drafts. The architecture must support a future runnable milestone that includes clean startup, seeded recruiter and candidate sign-in, roles, logout, and restart.

The product is expected to grow through the remaining Plane work items. This contract therefore favors explicit domain boundaries, stable terminology, and reversible decisions over technology or provider commitments.

## Goals

- Establish a shared product vocabulary for invitations, releases, attempts, and drafts.
- Define candidate and recruiter responsibilities without assuming implementation details.
- Define authorization, tenant isolation, validation, and audit expectations.
- Provide the next tickets with a bounded architecture and API contract to refine.
- Record unresolved behavior as open decisions instead of speculative requirements.

## Non-goals

- Runtime code, migrations, deployment, or infrastructure selection.
- Figma-derived UI implementation or visual design decisions.
- Provider-specific commitments not required by the CAST contract.
- Final product behavior for unsettled lifecycle, scoring, or notification rules.
- Changes to `README.md` or unrelated documentation.

## Actors

| Actor | Responsibility |
| --- | --- |
| Candidate | Receives an invitation, opens an assessment release, completes an attempt, and preserves draft work where allowed. |
| Recruiter | Creates or manages invitations, releases assessments, reviews attempt status, and handles candidate communications. |
| System operator | Starts and restarts the product in a controlled environment and verifies health, roles, and sign-in behavior. |
| Auditor or reviewer | Inspects recorded outcomes, ownership, authorization decisions, and delivery evidence. |

## Primary flows

### Invitation flow

1. A recruiter initiates an invitation for a candidate and an assessment context.
2. The system validates the recruiter’s authority and records the invitation intent.
3. The candidate receives a controlled invitation reference or token.
4. The system validates the invitation before exposing any assessment content.
5. Expiration, revocation, duplicate use, and invalid-token behavior are delivery decisions for later tickets unless recorded otherwise here.

### Release flow

1. A recruiter releases an invited assessment to a candidate.
2. The system confirms that the invitation is still valid and that the release belongs to the same assessment context.
3. The candidate can view released content only after authorization and validation succeed.
4. Unpublishing, replacement, or re-release behavior remains an open decision unless a later ticket defines it.

### Attempt flow

1. A candidate starts an attempt within a released assessment.
2. The system binds the attempt to the candidate, invitation, release, and allowed assessment content.
3. The candidate can continue, pause, submit, or encounter a failure state, subject to later product rules.
4. The system records attempt ownership, state transitions, and enough evidence for review.

### Draft flow

1. A candidate or recruiter can preserve incomplete work as a draft when the product permits it.
2. The system keeps draft ownership, visibility, and editability separate from submitted attempt data.
3. Draft promotion, deletion, retention, and conflict resolution remain open decisions.

## Module boundaries

| Module | Owns | Must not own |
| --- | --- | --- |
| Identity and access | Authentication, session identity, roles, authorization checks | Assessment lifecycle rules |
| Recruitment | Candidates, recruiters, invitations, release intent | Candidate answer evaluation |
| Assessment sessions | Releases, attempts, state transitions, session evidence | Delivery infrastructure |
| Drafts | Draft ownership, draft storage, draft-to-attempt promotion rules | Submission review workflow |
| Notifications | Controlled candidate communication and invitation delivery state | Assessment content authoring |
| Audit and review | Recorded ownership, decisions, and review evidence | Product workflow orchestration |

Each module must expose narrow interfaces. Cross-module calls should pass identifiers and validated context, not privileged internal state.

## Trust model

- Every request must establish the acting identity, role, and tenant or workspace boundary before domain work begins.
- Candidates may access only invitations, releases, attempts, and drafts authorized for their identity.
- Recruiters may manage only records within their assigned assessment context.
- Invitation tokens and other secrets must be handled server-side, validated, limited in scope, and excluded from logs.
- All input must be validated and sanitized at the boundary before it reaches domain logic.
- Ownership checks must occur for every read, update, submission, and draft operation.
- Failure responses must avoid leaking secrets, personal data, internal stack traces, or another tenant’s data.
- Audit records should capture actor, subject, action, outcome, and relevant identifiers without recording sensitive content unnecessarily.

## Non-functional requirements

| Area | Requirement |
| --- | --- |
| Security | Least privilege, tenant isolation, safe validation, secret and PII protection, and authorization checks on every protected operation. |
| Accessibility | WCAG 2.2 AA for key flows, including keyboard operation, visible focus, semantic landmarks, accessible names, and sufficient contrast. |
| Reliability | Clean startup, deterministic seeded sign-in, and restart behavior must be verifiable in the first runnable milestone. |
| Performance | Approved latency and resource budgets must be measured before dependent implementation; no route-level regressions are acceptable. |
| Maintainability | Domain terminology and contracts must remain consistent across tickets and documentation. |
| Privacy | Collect only assessment-necessary data, minimize retention, and avoid secret or PII leakage in logs and error responses. |

## Dependencies

- CAST-1 defines the epic scope and prerequisites. It remains open until CAST-21 and CAST-44 both have acceptance evidence.
- CAST-21 defines this architecture and delivery contract.
- CAST-44 is the next execution step and must be planned separately after this work is verified.
- Later tickets may refine lifecycle behavior, notifications, scoring, storage, and operational requirements.
- The full 54-item Plane export was not available in this checkout; this contract uses only the supplied CAST-21 brief and recorded open decisions.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Downstream tickets use different terminology | Contract drift and rework | Keep this document and the ADR as the controlled vocabulary; update them before dependent implementation. |
| Empty-repo history is mistaken for shipped behavior | False delivery evidence | Treat historical evidence as non-authoritative and require isolated-repo verification. |
| Unsettled product behavior becomes accidental implementation | Scope creep and rework | Mark uncertain rules as open decisions and require ticket-level approval. |
| Architecture overfits screenshots or absent design exports | Unnecessary UI coupling | Keep this ticket documentation-only and require future design evidence before UI work. |
| Trust boundaries are documented but not enforced | Security regression | Add authorization and isolation tests in runtime tickets. |

## Handoff

The next owner should:

1. Verify the four CAST-21 documents and their links.
2. Confirm that CAST-1 remains open until CAST-21 and CAST-44 acceptance evidence exists.
3. Plan CAST-44 separately using its own Plane notes and approval gate.
4. Resolve relevant open decisions before implementing runtime behavior.
5. Preserve the module boundaries, trust model, and interface definitions unless a later ticket explicitly changes them.

## Open decisions

| Decision | Current position |
| --- | --- |
| Invitation expiration and revocation rules | Not settled by the supplied CAST-21 brief. |
| Release replacement and re-release behavior | Not settled; avoid speculative fields. |
| Attempt pause, resume, and submission rules | Not settled; define in a later approved ticket. |
| Draft retention and promotion rules | Not settled; keep draft behavior separate from submission. |
| Notification channel and retry policy | Not settled; no provider commitment is allowed. |
| Scoring, evaluation, and review workflow | Not settled by this ticket. |
| Storage, queue, and deployment technology | Out of scope for CAST-21. |

## Related documents

- [Ticket contract](tickets.md)
- [Assessment boundaries ADR](adr/0001-assessment-boundaries.md)
- [Assessment session interfaces](api/assessment-sessions.md)
