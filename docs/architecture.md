# Interview OS — Product Architecture Contract

Ticket: CAST-21 (CAST-PLAN-01). This document is the source of truth for the
product foundation. Implementation status lives in [tickets.md](tickets.md);
boundary decisions live in [adr/](adr/); the assessment-sessions interface is
specified in [api/assessment-sessions.md](api/assessment-sessions.md).

## 1. Product context

Interview OS (CAST) is a multi-tenant interview assessment platform. Two
personas drive the product:

- **Recruiter** — creates assessments, releases versions, invites candidates,
  and reviews attempts.
- **Candidate** — receives an invitation, completes an assessment attempt,
  and receives a receipt.

Every record belongs to exactly one tenant (the customer organization). No
record crosses tenant boundaries; this is a hard trust requirement.

## 2. User flows (journey map)

Recruiter release-to-review journey:

1. Create or edit assessment content (owned by a later feature ticket).
2. Release an immutable version of the assessment.
3. Invite candidates against a released version.
4. Monitor attempts and review results.

Candidate entry-to-receipt journey:

1. Receive an invitation, tokenized and bound to one released version.
2. Start an attempt bound to that invitation.
3. Save progress as a draft while the attempt is open.
4. Submit the attempt and receive a receipt.

Sequence diagrams for both journeys are delivered by CAST-44 in
`docs/workflows/interview-os.md`.

## 3. Domain boundaries and ownership

| Domain | Owns | Notes |
|---|---|---|
| Identity & membership | Tenants, users, roles, tenant-scoped authorization | Next vertical slice after CAST-21 |
| Assessment sessions | Invitations, released versions, attempts, drafts | Interface frozen in [api/assessment-sessions.md](api/assessment-sessions.md); CAST-39 owns the interface |
| Content authoring | Assessment questions and structure | Out of scope for the first tickets |
| Delivery & receipts | Attempt submission and candidate receipts | Depends on attempts |

Cross-domain interaction happens only through the contracts listed above.
Domains never read another domain's storage directly.

## 4. Trust model

- Every request is authenticated and carries a tenant context; authorization
  is checked per request and scoped to the tenant.
- Invitation tokens are single-use, time-bounded, and bound to one released
  version and one invitee.
- Ownership contracts in
  [api/assessment-sessions.md](api/assessment-sessions.md) define who may
  read or mutate each resource; unauthorized access fails closed.
- Release versions are immutable once released; edits create a new version.

## 5. Non-functional requirements

- UI states: every screen covers failure, loading, empty, authorization,
  accessibility, and responsive states where applicable.
- Verification gates: shared pytest, TypeScript, Vitest, Playwright/axe, and
  production build checks run per the project index once tooling exists.
- Backward compatibility: the assessment-sessions contract is frozen before
  CAST-25 starts; breaking changes require a new ADR.

## 6. Risks

| Risk | Mitigation |
|---|---|
| Tenant data leakage across domains | Tenant-scoped authorization tests in the next vertical slice |
| Contract drift between domains | Frozen interface document owned by CAST-39 |
| Mutable released content corrupting attempts | Immutability decision in [adr/0001-assessment-boundaries.md](adr/0001-assessment-boundaries.md) |
| Tooling gaps masking regressions | Known command gaps recorded in [tickets.md](tickets.md) |

## 7. Dependency graph (text form)

```text
CAST-21 (architecture contract)
  └── CAST-44 (workflow diagrams + tickets board)
        └── identity & membership vertical slice (tenant-scoped authz tests)
              └── CAST-25 (feature work consuming the frozen contract)
                    └── CAST-39 (owns assessment-sessions interface)
                          └── CAST-55 (integration evidence)
```

## 8. Handoff conventions and checklist

Every ticket handoff records: files changed and why, command output, known
command gaps, rollback instructions, and the next dependency. Plane status is
always kept separate from local evidence.

- [ ] Changed files listed with reasons
- [ ] Tests/build output recorded, or gaps recorded explicitly
- [ ] Contract changes linked from every consumer
- [ ] Rollback steps recorded
- [ ] Next dependency named
