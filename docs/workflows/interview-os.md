# Interview OS — Workflow Diagrams

Ticket: CAST-44 (execution position 2 of 34). These diagrams document the
actual product state transitions and execution order for the two journeys in
[architecture.md §2](../architecture.md). Every route and state transition
below traces 1:1 to the shared contract in
[api/assessment-sessions.md](../api/assessment-sessions.md) (§2 endpoints,
§3 status and lifecycle rules). Schemas are not duplicated here; the
contract document is the single source of truth (ADR
[0001](../adr/0001-assessment-boundaries.md), D3).

Note: the assessment-sessions contract is a first-pass draft pending product
approval; these diagrams reflect that draft and must be revisited if the
contract changes.

## 1. Recruiter — release-to-review journey

Sequence: create/edit content, release an immutable version, invite
candidates against the released version, then monitor and review attempts.

```mermaid
sequenceDiagram
    participant R as Recruiter (tenant-scoped)
    participant S as Interview OS
    participant C as Candidate

    R->>S: POST /tenants/{tenant}/released-versions/{id}/release
    Note over S: ReleasedVersion draft → released (immutable, ADR 0001 D2)
    R->>S: POST /tenants/{tenant}/invitations
    Note over S: Invitation pending (token single-use, time-bounded)
    opt Revoke a pending invitation
        R->>S: POST /tenants/{tenant}/invitations/{id}/revoke
        Note over S: Invitation pending → revoked
    end
    C->>S: Accept invitation (see candidate journey §2)
    Note over S: Invitation pending → accepted (terminal)
    R->>S: GET /tenants/{tenant}/attempts/{id}
    Note over S: Read attempt and receipt state; in_progress → submitted
```

State transitions used (contract §1, §3):

| Resource | Transition | Trigger |
|---|---|---|
| ReleasedVersion | `draft → released` | release endpoint |
| ReleasedVersion | `released → archived` | contract §3; no dedicated route in §2 yet |
| Invitation | `pending → accepted` | candidate accept (terminal) |
| Invitation | `pending → revoked` | recruiter revoke |
| Invitation | `pending → expired` | token past `expires_at` |
| Attempt | `in_progress → submitted` | candidate submit (terminal) |
| Attempt | `in_progress → expired` | attempt window expiry |

## 2. Candidate — entry-to-receipt journey

Sequence: receive a tokenized invitation bound to one released version,
start an attempt, save drafts while open, then submit and receive a receipt.

```mermaid
sequenceDiagram
    participant C as Candidate (token-scoped)
    participant S as Interview OS

    C->>S: POST /invitations/{token}/accept
    Note over S: Invitation pending → accepted; Attempt created in_progress
    alt Token expired or already used
        S-->>C: 410 invitation_expired
    end
    C->>S: GET /attempts/{id}
    Note over S: Resume attempt metadata (in_progress only)
    loop While attempt is in_progress
        C->>S: PUT /attempts/{id}/draft
        Note over S: Last-write-wins draft save per attempt
    end
    C->>S: POST /attempts/{id}/submit
    Note over S: Attempt in_progress → submitted (terminal); receipt produced
    opt Late draft or submit attempt
        S-->>C: 409 attempt_not_open
    end
```

Failure paths (contract §4): `410 invitation_expired` for tokens past
`expires_at` or already used; `409 attempt_not_open` for draft/submit on a
non-`in_progress` attempt. Cross-tenant access fails closed with `forbidden`
or `not_found` (contract §5).

## 3. Traceability

| Diagram step | Contract endpoint | Contract state rule |
|---|---|---|
| Release version | `POST /tenants/{tenant}/released-versions/{id}/release` | `draft → released` (`→ archived` per §3) |
| Create invitation | `POST /tenants/{tenant}/invitations` | `pending` |
| Revoke invitation | `POST /tenants/{tenant}/invitations/{id}/revoke` | `pending → revoked` |
| Review attempt | `GET /tenants/{tenant}/attempts/{id}` | read receipt state |
| Accept invitation | `POST /invitations/{token}/accept` | `pending → accepted` |
| Resume attempt | `GET /attempts/{id}` | `in_progress` |
| Save draft | `PUT /attempts/{id}/draft` | last-write-wins while open |
| Submit attempt | `POST /attempts/{id}/submit` | `in_progress → submitted` |

Implementation status lives in [tickets.md](../tickets.md).
