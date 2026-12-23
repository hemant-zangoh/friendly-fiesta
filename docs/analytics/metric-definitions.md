# Product metric definitions

## Document control

- Ticket: CAST-49 / T-07 (Product metric definition doc)
- Repository: `hemant-zangoh/friendly-fiesta`
- Base branch: `main`
- Status: approved documentation-only PM deliverable
- Source: Plane CAST-49 brief and the CAST-21 architecture, boundary, contract,
  workflow, foundation-schema, and dashboard material present in this checkout

This document defines logical measures. It does not create events, routes, migrations,
runtime analytics, or UI. Current dashboard values are fixtures, not pipeline evidence.

## Measurement conventions

### Time

- Timestamps are UTC in ISO 8601.
- Periods are half-open: `[start, end)` includes `start` and excludes `end`.
- Daily periods run midnight-to-midnight UTC; weekly periods run Monday-to-Monday UTC.
- “Completed this week” means the current ISO week, not a rolling seven-day window.
- Snapshot metrics use a named `as_of` timestamp and are not summed across periods.

### Cohorts and occurrences

- A cohort metric assigns an entity to the period of its defining event.
- Follow-on events remain in that cohort until the reporting cutoff.
- An occurrence metric assigns each event to its own period.
- Conversion metrics use cohorts; never pair a cohort numerator with an unrelated
  occurrence denominator unless both sides are explicitly labeled occurrence measures.

### Tenancy and entities

- Every persisted measure is filtered by `organization_id` before aggregation.
- No dashboard measure combines tenants; cross-tenant reporting requires later approval.
- Candidate, assessment, invitation, attempt, submission, and review links must remain
  inside one tenant; reviews are attributed through submission and session.
- Output is aggregate-only and excludes identity, tokens, content, and personal data.

### Missing and invalid data

- Zero is a count only when the source confirms no matching record exists.
- Unavailable source data is `N/A`, not zero.
- A ratio with a zero denominator is `N/A`, not 0%.
- Missing, non-comparable, or future required timestamps are excluded and reported as
  data-quality exceptions.
- Unknown or inconsistent tenants are excluded, never reassigned.
- Missing invitation linkage prevents invitation-cohort attribution but does not erase
  an otherwise valid attempt.

## Event grain

These are logical events, not claims that an event stream already exists.

| Event | Recorded when | Grain and attribution |
| --- | --- | --- |
| `assessment_invited` | Authorized invitation creation succeeds | One invitation; tenant, candidate, assessment, actor, created time |
| `attempt_started` | A persisted session starts successfully | One session; tenant, candidate, version, invitation where known, start time |
| `attempt_submitted` | A started attempt becomes a submission | One submission; tenant, session, candidate, version, submit time |
| `assessment_reviewed` | A reviewer records an outcome | One review; tenant, submission, reviewer, outcome, reviewed time |

Record each event once per grain. Replays, retries, refreshes, and progress updates do
not create additional events.

## Metric contracts

Every metric below is tenant-scoped before its numerator and denominator are calculated.

### Invitation

- **Invitations issued**: distinct `invitation_id` invite events in the period; denominator n/a; occurrence period; deduplicate invitation; unavailable source is `N/A`.
- **Invitations pending**: distinct invitations at `as_of` without a successful start; denominator n/a; snapshot; deduplicate invitation; unavailable state is `N/A`; expiration and revocation remain open.
- **Invitation-to-start rate**: `started_invitations / issued_invitations`; distinct cohort invitations; zero denominator is `N/A`; multiple attempts remain open, so this counts invitation outcomes.

### Attempt

- **Attempts started**: distinct `session_id` start events in the period; denominator n/a; occurrence period; resumes and progress updates do not add starts; unavailable source is `N/A`.
- **Start-to-submit rate**: `submitted_attempts / started_attempts`; distinct cohort attempts; zero denominator is `N/A`; an occurrence-only alternative must be labeled separately.
- **Active assessments**: distinct sessions active and not submitted at `as_of`; denominator n/a; snapshot; draft saves do not add sessions; unavailable state is `N/A`.

### Submission

- **Submissions received**: distinct `submission_id` submit events in the period; denominator n/a; occurrence period; deduplicate submission; unavailable source is `N/A`.
- **Completed this week**: distinct submissions with `submitted_at` in the current Monday-to-Monday UTC week; denominator n/a; occurrence period; do not infer completion from drafts or reviews.
- **Start-to-review-ready rate**: `review_ready_attempts / started_attempts`; distinct cohort attempts; review-ready means submission eligible by cutoff; zero denominator is `N/A`; this does not imply acceptance.

### Review

- **Awaiting review**: distinct submitted sessions at `as_of` without a completed review; denominator n/a; snapshot; completed means reviewer and non-empty outcome; outcomes and re-review remain open.
- **Review completion rate**: `reviewed_submissions / submitted_sessions`; distinct cohort submissions; multiple reviews do not increase the numerator; zero denominator is `N/A`.
- **Reviews completed**: distinct completed `review_id` review events in the period; denominator n/a; occurrence period; counts reviews, not submissions.
- **Median review turnaround**: median `reviewed_at - submitted_at` for distinct submissions completed in the period; denominator n/a; occurrence period; first completed review wins unless later ruled otherwise; missing or negative times are excluded.

## Worked examples

### Zero denominator

A cohort has zero invitations and zero starts. Invitation-to-start rate is `N/A`, not
0%. Counts remain zero only when their sources are available.

### Mixed periods

Ten invitations are issued in Week 1; three start by its end, giving `3 / 10 = 30%`.
Two more of the same invitations start in Week 2, so the Week 1 cohort becomes
`5 / 10 = 50%` at that cutoff. Week 2 issuance is a separate occurrence count.

Twenty attempts start in Week 1; five submit in Week 2. Their Week 1 start-to-submit
cohort rate is `5 / 20 = 25%` at the Week 2 cutoff. “Week 2 submissions / Week 2 starts”
is a different occurrence ratio and does not replace it.

### Snapshot

Eight invitations have no start at `as_of`; invitations pending is 8. It is not added to
earlier snapshots and requires no denominator.

## Implementation alignment and gaps

The dashboard labels align with these definitions, but their fixture values are not live
analytics. The foundation schema provides tenant-scoped sessions, submissions, and
reviews; it does not yet provide a dedicated invitation table or shared event stream.

## Open decisions preserved

- Invitation expiration, revocation, duplicates, delivery, and retries.
- Release replacement, unpublishing, re-release, and versioning.
- Multiple attempts, concurrency, limits, and re-submission.
- Draft availability, retention, promotion, and deletion.
- Review outcomes, re-review, submission locking, and scoring handoff.

Until those decisions are approved, dependent measures use the narrow interpretation
above and report unavailable evidence as `N/A`.

## Related documents

- [Product architecture](../architecture.md)
- [Delivery contract](../tickets.md)
- [Assessment boundaries ADR](../adr/0001-assessment-boundaries.md)
- [Assessment session interfaces](../api/assessment-sessions.md)
- [Interview OS workflow](../workflows/interview-os.md)
