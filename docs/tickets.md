# Interview OS delivery contract

## Ticket sequence

This file records the CAST-21 delivery state and the handoff boundary for the next approved ticket. It is not a replacement for Plane and does not claim completed runtime work.

| Ticket | Title | State | Acceptance evidence |
| --- | --- | --- | --- |
| CAST-1 | Epic scope and prerequisites | Open | Requires CAST-21 and CAST-44 acceptance evidence before closure. |
| CAST-21 | Establish product architecture and delivery contract | Documentation implemented; pending user review and PR approval | Four approved documents created and verified in the isolated repository. |
| CAST-44 | Next execution step | Not started | Requires a separate plan, explicit approval, implementation, and verification evidence. |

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

## Change control

- Update these documents only when an approved ticket changes the contract.
- Keep unresolved product behavior in open-decision sections.
- Preserve the 500-line-per-file limit and the approved scope boundaries.
