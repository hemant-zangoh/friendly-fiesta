# Interview OS workflow diagrams

## Document control

- Ticket: CAST-44 / T-03 (Commit workflow diagrams + tickets board)
- Repository: `hemant-zangoh/friendly-fiesta`
- Base branch: `main`
- Status: approved documentation-only workflow record for the isolated repository
- Source of truth: Plane project `ce51dab5-1de9-4132-98ab-a7df86606770`, work item CAST-44
- Derived from: `docs/architecture.md` (primary flows and module boundaries),
  `docs/adr/0001-assessment-boundaries.md` (invitation, release, attempt, and draft boundaries),
  and `docs/api/assessment-sessions.md` (interfaces and state expectations)

This document describes documented product state transitions and execution order at contract level.
It is not implementation evidence: this repository contains no runtime code. Rules that the
CAST-21 contract documents mark as open decisions are labeled as such and are not drawn as
settled behavior.

## Diagram 1: recruiter release-to-review

Recruiter-side execution order: invitation creation, invitation validation, release, attempt
recording, and review evidence. Every release and validation step enforces the acting identity,
role, and tenant boundary defined in the architecture trust model.

```mermaid
flowchart TD
    R[Recruiter] -->|creates within assigned context| INV[Invitation recorded: candidate and assessment context]
    INV --> VAL{Validate invitation}
    VAL -->|valid and in same context| REL[Release created: binds candidate, invitation, context]
    VAL -->|invalid, expired, or revoked| SAFEV[Safe generic validation failure, outcome audited]
    REL -->|crosses candidate or tenant boundary| REJB[Boundary rejection, outcome audited]
    REL --> VIS[Released content visible to candidate after authorization]
    VIS --> ATT[Attempt starts and progress is recorded with ownership]
    ATT --> SUB[Submission finalized and preserved as review evidence]
    SUB --> REV[Auditor or reviewer inspects outcomes and ownership]
    SAFEV --> AUD[(Audit record: actor, subject, action, outcome)]
    REJB --> AUD
    SUB --> AUD
    REV --> AUD
```

## Diagram 2: candidate entry-to-receipt

Candidate-side execution order: invitation reference, validation, released content access,
attempt execution with the separate draft branch, and the submission receipt. Failure states use
safe generic responses that do not reveal whether a reference exists or leak assessment content.

```mermaid
flowchart TD
    C[Candidate] -->|presents invitation reference| IV{Validate invitation}
    IV -->|safe generic failure| NF[Not found or unauthorized]
    IV -->|valid| RC[Read released assessment content]
    RC -->|ownership or tenant check fails| NF
    RC --> START[Start attempt bound to candidate, invitation, release, content]
    START --> CONT[Continue attempt, transitions validated and evidence preserved]
    CONT -->|product permits drafts, open decision| DRAFT[Preserve draft separate from submission data]
    DRAFT --> CONT
    CONT -->|submit| FIN[Submission finalized, duplicate submission blocked unless later ticket allows]
    FIN --> RECAP[Receipt: confirmation recorded without leaking content in errors]
    NF --> AUD2[(Audit record: outcome only, no secret or personal data)]
    RECAP --> AUD2
```

## Execution order summary

1. Identity, role, and tenant boundary are established before any domain work.
2. Invitation intent is recorded by an authorized recruiter, then validated before content visibility.
3. Release binds candidate, invitation, and assessment context; content becomes visible only after validation.
4. Attempt execution records ownership and explicit, reviewable state transitions.
5. Drafts, where permitted, stay separate from submitted attempt data.
6. Submission produces a receipt and audit evidence for review.

## Open decisions preserved from CAST-21

- Invitation expiration, revocation, duplicate use, and invalid-token response shapes.
- Release replacement, unpublishing, re-release, and versioning.
- Attempt pause, resume, multiple attempts, concurrency, and limits.
- Draft availability, retention, promotion, deletion, and conflict resolution.
- Notification channel, delivery state, and retry policy.
- Scoring, evaluation, and submission locking.

## Related documents

- [Product architecture](../architecture.md)
- [Assessment boundaries ADR](../adr/0001-assessment-boundaries.md)
- [Assessment session interfaces](../api/assessment-sessions.md)
- [Delivery contract](../tickets.md)
