# Interview OS threat model — security, privacy, and abuse controls

## Document control

- Ticket: CAST-31 / CAST-PLAN-18 (Threat-model security, privacy, and abuse controls)
- Repository: `hemant-zangoh/friendly-fiesta`
- Base branch: `main`
- Status: approved security/privacy and abuse control record for the isolated repository
- Source of truth: Plane project `ce51dab5-1de9-4132-98ab-a7df86606770`, work item CAST-31
- Derived from: `docs/architecture.md` (trust model and module boundaries),
  `docs/adr/0001-assessment-boundaries.md`, and `docs/api/assessment-sessions.md`
- Prerequisite: CAST-21 architecture contract is present and met in this checkout.

This document is a greenfield creation. Historical "Done" evidence and file paths from the
Meetily-Test workspace do not describe this isolated repository and are not reused here.

## Scope

Threat-model coverage for authentication, tenant isolation, the delegated runner sandbox,
AI and provider integrations, uploads, PII, logging, abuse, retention, and incident
response, with prioritized controls recorded below.

Out of scope: unapproved adjacent product features, unrelated Plane projects, and
provider-specific commitments not required by the CAST contract. Header policy details are
owned by T-08 and are deliberately not decided here.

## Method

1. Inventory assets and classify sensitivity.
2. Draw trust boundaries from the CAST-21 module boundaries.
3. Identify threats per boundary and record mitigations, owners, and status.
4. Record policy decisions and blocked integrations explicitly instead of assuming them.

## Asset inventory

| ID | Asset | Sensitivity | Owner module |
| --- | --- | --- | --- |
| A-01 | Candidate identity and contact data | High (PII) | Recruitment |
| A-02 | Invitation references and tokens | High | Recruitment |
| A-03 | Released assessment content | Medium-High (confidential) | Assessment sessions |
| A-04 | Attempt answers and draft work | High (PII-adjacent, confidential) | Assessment sessions / Drafts |
| A-05 | Session identity, roles, and tenant membership | High | Identity and access |
| A-06 | Provider credentials and API keys | Critical | Operations / Identity and access |
| A-07 | Audit records and review evidence | Medium-High | Audit and review |
| A-08 | Application configuration and secrets | Critical | Operations |

## Trust boundaries

| ID | Boundary | Enforcement point |
| --- | --- | --- |
| TB-1 | Public internet to edge | Header policy, TLS, and rate limits — details owned by T-08 |
| TB-2 | Candidate client to product | Invitation validation, safe generic failures, ownership checks |
| TB-3 | Recruiter client to product | Role check against the assigned assessment context |
| TB-4 | Product to delegated runner sandbox | Sandbox isolation, least privilege, no direct datastore access |
| TB-5 | Product to AI/provider integrations | Blocked pending approval (see PD-1) |
| TB-6 | Product to datastore | Tenant scoping on every read and write |
| TB-7 | Operations to logs and secrets | Secrets server-side only; no secret or PII values in logs |

## Threat areas, mitigations, and owners

Owners are module owners from the CAST-21 architecture contract. Named individuals are
pending assignment in the Plane threat register and are not invented here.

| ID | Area | Threat | Mitigation | Owner module | Status |
| --- | --- | --- | --- | --- | --- |
| T-01 | Authentication | Credential theft and session hijack | Server-side sessions, safe generic errors, no secrets in client or logs | Identity and access | Contract defined |
| T-02 | Tenant isolation | Cross-tenant or cross-candidate data access | Ownership and tenant checks on every interface in the assessment API contract | Assessment sessions | Contract defined |
| T-03 | Sandbox | Delegated runner escape or datastore reach-through | Isolated sandbox, least privilege, identifier-only handoffs | Delivery infrastructure | Design control recorded |
| T-04 | AI and providers | Data egress to unapproved providers | Integrations blocked pending approval (PD-1); disabled in production config | Operations | Blocked by policy |
| T-05 | Uploads | Malicious or oversized uploads | Type, size, and content validation before storage; safe storage outside the web root | Assessment sessions | Control required before upload feature |
| T-06 | PII | Exposure of candidate personal data | Minimize collection, no PII in logs or error responses, access limited to owning tenant | Recruitment | Contract defined |
| T-07 | Logging | Secret or PII leakage through logs | Redaction contract; `Settings.secret_key` excluded from representations and log output | Operations | Implemented in config boundary |
| T-08 | Abuse | Enumeration, brute force, scraping | Rate limits, safe generic validation failures, audited outcomes | Edge / Identity and access | Details owned by T-08 |
| T-09 | Retention | Indefinite or unapproved data retention | Retention policy approval required before retention decisions are implemented | Audit and review | Open decision |
| T-10 | Incident response | Unidentified high-impact attack | Kill switches, rollback, incident runbook, staged exposure | Operations | Runbook pending |

## Policy decisions

- PD-1: Private data and provider integrations are blocked pending approval of retention,
  roles, and data access. The production configuration enforces this by keeping provider
  integrations disabled regardless of environment flags.
- PD-2: Header policy details (CSP, HSTS, and related response headers) are owned by T-08
  and are not decided in this ticket.
- PD-3: Configuration boundary — `backend/app/core/config.py` separates `development` from
  `production`. Production defaults are safe: debug disabled, providers disabled, secrets
  from the environment only, and no default secret fallback.
- PD-4: Secrets live server-side only, come from the environment, and must never appear in
  logs, error responses, or representations.
- PD-5: Audit outcomes are recorded without secret or personal data, matching the workflow
  diagrams in `docs/workflows/interview-os.md`.

## Configuration boundary

`backend/app/core/config.py` owns the production-versus-development separation:

- `ENVIRONMENT` selects `development` (default) or `production`; unknown values are rejected.
- Development may enable debug and provider-integration flags explicitly.
- Production forces `debug=False`, forces `provider_integrations_enabled=False` (PD-1),
  and requires `SECRET_KEY` to be provided via the environment; blank or missing values
  yield no secret rather than a fallback.
- `backend/tests/test_security_policy.py` covers safe defaults, the production boundary,
  ownership of each flag, and the no-secret-in-representation contract.

## Known limitations and open decisions

- The full 54-item Plane export was not available in this checkout; decisions here follow
  the CAST-31 brief and the CAST-21 contract only.
- No design or Figma exports are required for this ticket; none were supplied.
- Retention durations, rate-limit thresholds, CSP values, and audit-log schemas remain
  owned by their tickets and are not decided here.
- Named owners await the Plane threat register; module ownership is recorded for now.
- This checkout contains no `frontend/`; frontend security gates cannot run here and are
  recorded as a known gap, consistent with prior ticket handoffs.

## Related documents

- [Product architecture](docs/architecture.md)
- [Assessment boundaries ADR](docs/adr/0001-assessment-boundaries.md)
- [Assessment session interfaces](docs/api/assessment-sessions.md)
- [Workflow diagrams](docs/workflows/interview-os.md)
- [Delivery contract](docs/tickets.md)
