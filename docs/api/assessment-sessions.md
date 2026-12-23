# Assessment session interfaces

## Purpose

This document defines contract-level interfaces for invitation, release, attempt, and draft flows. It is not an implementation-ready API specification and must not be used to generate runtime schemas without an approved ticket.

## Contract conventions

- All identifiers are opaque strings.
- Timestamps, if present, are UTC and expressed in ISO 8601.
- Every protected operation requires an authenticated actor and an explicit role check.
- Every operation must enforce tenant or workspace isolation and record ownership.
- Input is validated and sanitized at the boundary before domain processing.
- Errors must be safe, consistent, and free of secrets, PII, and stack traces.
- Field names, status names, and response shapes remain open decisions until later tickets approve them.

## Invitation interface

### Create invitation

Actor: recruiter.

Purpose: express intent to invite a candidate to an assessment context.

Required semantics:

- Verify the recruiter is authorized for the assessment context.
- Bind the invitation to the candidate and assessment context.
- Produce a controlled candidate reference or token without exposing secrets in logs.
- Reject missing, unauthorized, or inconsistent context.

Open decisions: duplicate invitations, expiration, revocation, and delivery channel.

### Validate invitation

Actor: candidate or system.

Purpose: confirm that an invitation reference is valid before assessment content becomes visible.

Required semantics:

- Verify the reference belongs to the acting candidate context.
- Verify the invitation is still usable.
- Avoid revealing whether an invalid reference exists beyond a safe generic failure.
- Record validation outcome for audit.

Open decisions: invalid-token response shape, retry limits, and token lifetime.

## Release interface

### Release assessment

Actor: recruiter.

Purpose: make an invited assessment available to a candidate.

Required semantics:

- Verify the invitation is valid and belongs to the same assessment context.
- Bind the release to the candidate and assessment context.
- Make released content visible only after successful authorization.
- Reject releases that cross candidate or tenant boundaries.

Open decisions: replacement, unpublishing, re-release, and versioning.

### Read release

Actor: candidate.

Purpose: retrieve released assessment content for an authorized attempt context.

Required semantics:

- Verify candidate identity and release ownership.
- Return only content allowed for that release.
- Provide a safe not-found or unauthorized response without leaking data.

Open decisions: content representation and pagination.

## Attempt interface

### Start attempt

Actor: candidate.

Purpose: begin an attempt within a released assessment.

Required semantics:

- Verify the release is visible to the candidate.
- Bind the attempt to candidate, invitation, release, and allowed content.
- Reject attempts that cross candidate, release, or tenant boundaries.
- Record the attempt start state.

Open decisions: multiple attempts, concurrency, and attempt limits.

### Update attempt

Actor: candidate.

Purpose: continue or preserve attempt progress.

Required semantics:

- Verify the actor owns the attempt.
- Validate state transitions before applying changes.
- Preserve enough evidence for review and recovery.
- Reject unauthorized or inconsistent transitions.

Open decisions: pause, resume, submission, and failure recovery.

### Submit attempt

Actor: candidate.

Purpose: finalize an attempt.

Required semantics:

- Verify ownership and allowed final state.
- Prevent invalid or duplicate submission unless a later ticket defines it.
- Record submission outcome without leaking assessment content in errors.

Open decisions: submission locking, late submission, and scoring handoff.

## Draft interface

### Create or update draft

Actor: candidate, subject to later approval.

Purpose: preserve incomplete work separate from submitted attempt data.

Required semantics:

- Verify draft ownership and tenant boundary.
- Keep draft data separate from attempt submission data.
- Validate allowed draft transitions.
- Reject writes that would alter another actor’s draft.

Open decisions: draft availability, conflict resolution, and field schemas.

### Promote or delete draft

Actor: candidate, subject to later approval.

Purpose: move a draft toward an attempt or remove incomplete work.

Required semantics:

- Verify ownership and current draft state.
- Do not treat promotion as submission.
- Record the outcome for audit.

Open decisions: retention, promotion rules, and deletion policy.

## State and error expectations

Every interface must support these product states even where the final schema is open:

- Success and confirmation states.
- Validation failure states.
- Authorization and ownership failure states.
- Not-found and unavailable-resource states.
- Loading and empty states for candidate-facing views.
- Accessible error messages with semantic feedback.

## Accessibility and responsive requirements

Future candidate-facing implementations must preserve WCAG 2.2 AA behavior:

- All actions must be keyboard operable with visible focus.
- Errors must be announced and associated with relevant fields or regions.
- Landmarks, headings, and accessible names must be semantic.
- Contrast must meet the approved threshold.
- Layout must remain usable across approved responsive sizes.

These requirements do not authorize UI implementation in CAST-21.

## Related documents

- [Product architecture](../architecture.md)
- [Delivery contract](../tickets.md)
- [Assessment boundaries ADR](../adr/0001-assessment-boundaries.md)
