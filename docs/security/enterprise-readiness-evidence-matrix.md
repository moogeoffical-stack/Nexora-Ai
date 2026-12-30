# Nexora AI — Enterprise Readiness Evidence Matrix

Date: 2026-12-30
Branch: `security/tenant-isolation-implementation`
Status: internal readiness document; not a certification, audit opinion, or production-readiness claim.

## Purpose

Give company and bank reviewers a precise distinction between implemented safeguards, code-level groundwork, externally configured integrations, and controls that still require independent evidence. Never describe a planned or mocked capability as live.

## Current evidence and limitations

| Review area | Evidence currently available | Current status | What must happen before an enterprise claim |
|---|---|---|---|
| Authentication | Google Login has previously been verified for the approved owner account. The branch contains OIDC issuer/subject validation helpers. | Owner login previously tested; employee membership flow is not wired into the app. | Implement and independently verify the server-only identity-link lookup; test employee lifecycle and revocation. |
| Tenant isolation | Sealed tenant context, tenant-scoped query/payload builders, and mocked adapter tests exist on the Draft branch. | Code groundwork only; active app ticket/log paths remain unscoped. | Wire every tenant-owned path behind the trusted context after schema/grants review; run staging tenant A/B negative tests. |
| Database permissions | Existing anon ticket permission is INSERT-only and must remain so. A prior dashboard view showed private schema not exposed. | Effective grants, default privileges, RLS, constraints, and server-side lookup route are not independently verified. | Review actual database metadata and policies with an authorized administrator; retain least privilege. |
| Ticket handling | Existing single-tenant ticket creation/persistence was previously tested; isolated adapter methods have synthetic network-mocked tests. | Existing production path is not tenant-scoped. | Review ownership column/write path, then test create/read/update and cross-tenant denial in isolated staging. |
| Audit logs | Existing masking safeguards and logging flow are present; tenant-scoped adapter groundwork exists. | Active audit log writes/reads are not tenant-scoped. | Preserve masking, define retention/access policy, add trusted ownership, and verify tenant-scoped access in staging. |
| Gmail notifications | Gmail integration test previously sent successfully to the approved owner inbox. | A prior successful test does not prove every current configuration or tenant-specific routing. | Verify per-tenant destination ownership, secrets handling, retries, idempotency, and delivery audit in staging. |
| Support handoff | A previous integration test received HTTP 200 from the configured webhook. | Does not prove tenant isolation or downstream human response. | Verify tenant-specific routing, payload minimization, retry controls, and recipient authorization. |
| Knowledge Base and settings | Current app stores these values in Streamlit session state; strict tenant payload/filter helpers exist only as groundwork. | Not a persistent tenant-owned institutional store. | Approve schema, roles, versioning, publication workflow, retention, and tenant-isolated retrieval before implementation. |
| AI answer governance | Product design requires approved institutional knowledge and refusal when policy/fees/requirements are unknown. | Must be validated against each institution's approved content and workflows. | Establish source approval, freshness/expiry, citations or provenance, refusal tests, and human review. |
| Fraud and risk workspace | Rule-based manual risk-signal review exists as an MVP concept. | Not live fraud detection and not a finding that fraud occurred. | Keep wording explicit; institution-specific validation and governance required before operational use. |
| Compliance workspace | Checklist-style guidance is an MVP concept. | Not legal advice, regulatory certification, or an audit. | Obtain institution/legal/compliance review and maintain jurisdiction-specific evidence. |
| Predictive analytics | Descriptive trend summaries are an MVP concept. | Not a validated forecasting or decision model. | Define data provenance, evaluation, bias/error monitoring, and human decision controls. |
| Capacity and availability | No measured multi-tenant load or resilience evidence is recorded in this branch. | Capacity, SLA, and 24/7 production availability are unverified. | Run load, concurrency, failure-recovery, backup/restore, and monitoring exercises before publishing an SLA. |
| Security assurance | Unit/regression checks have passed for recorded commits. | CI is not a penetration test, independent audit, or live database isolation test. | Conduct threat modelling, dependency/secrets review, staging abuse tests, and independent security review. |

## Non-negotiable release gates

1. A verified OIDC issuer + subject maps to exactly one approved Supabase Auth user through a server-only lookup; no email/domain/Google-sub-to-UUID guessing.
2. Company membership and role are derived only from trusted `company_members` records. Multiple memberships require explicit selection and server-side revalidation.
3. All tenant-owned reads, writes, updates, caches, exports, background jobs, settings, Knowledge Base operations, and notifications use the resolver-issued tenant context.
4. Database constraints, grants, default privileges, RLS, and the lookup transport are independently reviewed. Do not expose the private schema or grant broad client access as a shortcut.
5. Historical rows without provable ownership are quarantined; display labels are not evidence for tenant backfills.
6. Synthetic staging tests prove tenant A cannot read, modify, export, or trigger notifications for tenant B, including when record identifiers collide.
7. Existing safeguards remain intact: anon ticket permissions stay INSERT-only; sensitive-data masking and prompt-injection controls remain enabled; no real customer or bank data is used in demos.
8. Institution-approved knowledge, retention, escalation, incident response, recovery, and human oversight are documented and tested.
9. Availability, capacity, support commitments, and any SLA are published only after measurement and operational approval.

## Approved external positioning while gates remain open

Nexora AI may be described as an enterprise-oriented customer-support assistant prototype with a controlled MVP roadmap and selected integrations previously tested. It must not currently be described as multi-tenant production-ready, independently certified, live fraud detection, connected to core banking records, or guaranteed 24/7 with an SLA.

For demonstrations, use synthetic data and clearly label sandbox or test integrations. Do not show credentials, customer records, bank balances, or unapproved institutional policy.

## Change control

This document is branch-only guidance. It does not authorize SQL execution, schema/grant/RLS changes, secret changes, deployment, production traffic changes, or PR merge. Keep PR #20 Draft until the release gates are met and the owner separately approves the next stage.


## Additional review evidence — 2026-12-30

The following branch-only reviews were completed after the matrix's initial draft:

- `docs/security/oidc-tenant-resolver-review.md`: reviewed the OIDC bridge, resolver, and synthetic tests. Claim validation and fail-closed membership-selection logic have broad unit coverage, but no concrete Supabase identity-link lookup adapter is implemented or wired.
- `docs/security/tenant-data-and-notification-review.md`: reviewed tenant data builders, mocked PostgREST adapter, and notification dispatch contract. These are isolated helpers; they do not establish database-enforced isolation or live notification routing.
- `docs/security/streamlit-session-state-audit.md` and `docs/security/live-app-tenant-path-audit.md`: live app paths still include unscoped ticket/audit-log operations, and Settings/Knowledge Base remain session-local rather than persistent tenant-owned records.
- `docs/security/supabase-membership-lookup-preflight.md`: the previously shared dashboard view showed the `private` schema unexposed and no functions exposed. Actual types, foreign keys, effective grants/default privileges, and a usable server-only lookup transport remain unverified.

### Current implementation decision

Do not wire the adapters into `app.py` yet. The safe next step is to obtain redacted, read-only metadata evidence from the authorized Supabase project administrator, then approve a server-only identity lookup and tenant ownership model. No schema or production changes are implied by this matrix.

The branch remains a Draft PR. Documentation reviews and synthetic tests must not be represented as staging isolation proof, independent security audit, or multi-tenant production readiness.


## Live Supabase membership inspection update — 2026-12-30

The project administrator shared results from SELECT-only metadata queries against the target Supabase project. The detailed redacted record is in `docs/security/supabase-live-membership-metadata-observations-2026-12-30.md`.

**New critical blocker:** `public.company_members` has an `members_insert` policy for `authenticated` with NULL `qual` and NULL `with_check`, while the privilege query reports `authenticated` has table-level INSERT. If RLS is enabled, this INSERT policy does not constrain the inserted membership pair; if RLS is disabled, RLS is not protecting the table. Effective RLS flags still need verification. No tenant onboarding or live membership flow may proceed until this is independently reviewed and a restrictive, approved provisioning path is implemented.

Additional observations: `user_id` had no foreign key returned; `company_id` had a foreign key; helper-function EXECUTE was granted to `authenticated` and `postgres` with no PUBLIC grant row; the privilege query unexpectedly showed no table privileges for `service_role`; no triggers were returned. The constraints query's five result rows were not shared in detail, so no uniqueness/primary-key claims are made.

Only SELECT-only metadata queries were executed. No production data, schema, RLS, grants, secrets, or deployment were changed. This evidence strengthens the no-go decision; it does not establish multi-tenant readiness.
