# Staging tenant-isolation integration test plan

**Status: plan only.** This document does not connect to Supabase, execute SQL, create test users, change project settings, or use production records.

## Purpose

Define the minimum safe integration test needed to prove that two independently authenticated tenants cannot access each other's tickets, audit logs, settings, knowledge-base records, or notification events.

Passing these tests is a prerequisite for considering tenant isolation complete. Unit tests of filter builders are not a substitute.

## Environment and safety prerequisites

Do not begin execution until all of the following are true:

- A separate, non-production Supabase project is explicitly designated for staging.
- The project administrator confirms the schema, tables, effective grants, RLS policies, and approved server-only membership lookup route.
- A reviewed migration has been approved and applied to staging only.
- Synthetic test identities and synthetic records are created; no real customer, bank, card, credential, or production data is copied.
- The staging app uses staging-only credentials and destinations. Gmail/webhook tests must target controlled test sinks, never real customer or bank recipients.
- Logs and test reports redact tokens, secrets, email addresses where unnecessary, and customer-like payloads.
- A rollback/reset procedure for staging fixtures is documented.

If any prerequisite is missing, stop and report the blocker. Never substitute the production project.

## Synthetic fixture

Create two tenants with unrelated immutable UUIDs:

- Tenant A: `company_id=A`, identity `issuer+subject=A`.
- Tenant B: `company_id=B`, identity `issuer+subject=B`.

Create distinct owner/admin/agent test identities as needed. Include negative membership fixtures: unknown, disabled, revoked, duplicate, malformed, wrong-issuer, and unsupported-role identities.

Create synthetic records in each tenant, including the same deliberately reused ticket identifier in both tenants. Include separate audit-log, institution-setting, knowledge-base, and notification/outbox fixtures. All values must be clearly marked synthetic.

## Required test cases

### Identity and membership

- Valid A identity resolves only to A; valid B identity resolves only to B.
- Wrong issuer, unknown subject, disabled/revoked membership, duplicate membership, malformed row, invalid company UUID, lookup timeout, and lookup exception all fail closed.
- A caller cannot supply or override the resolved company ID.
- Role checks deny actions outside the assigned role.

### Tickets

- A can list/read only A tickets; B can list/read only B tickets.
- A cannot read B's ticket even when it knows the exact ticket ID, including the deliberately shared ID.
- A cannot update, delete, export, or change the status of B's ticket by ID, filter manipulation, or request-body fields.
- Repeat the same tests with A and B reversed.
- Assert that the database returns no unauthorized row and that no unauthorized write occurs; do not rely only on UI hiding.

### Audit logs, settings, and knowledge base

- A cannot list, search, read, modify, or export B's logs.
- A cannot read or alter B's institution settings or knowledge-base content.
- Search/retrieval results for A contain no B records, including cached or previously indexed content.
- Missing tenant context causes denial before any protected database call.

### Notifications and background work

- A cannot inspect, retry, redirect, or dispatch B's email or webhook events.
- Each event's destination is selected from approved tenant-owned server configuration, not display names, session state, or request payloads.
- Idempotency keys, retries, queue messages, and background jobs remain tenant-scoped.
- Test only with controlled staging mailboxes and webhook sinks.

### Concurrency and regression

- Run concurrent A and B requests and verify no shared session state, cache entries, tenant context, or destinations.
- Verify anon/authenticated client roles cannot read protected membership, ticket, or log data.
- Re-run existing login, ticket creation, masking, prompt-injection, multilingual, Gmail, webhook, and risk-triage regression tests in staging.
- Confirm failures and timeouts fail closed without leaking cross-tenant data.

## Evidence required for each test

Record:

- Test ID and synthetic tenant/identity labels (A/B), never secrets or tokens.
- Operation and expected outcome.
- Actual HTTP/database outcome and row count.
- Whether a write occurred; for denied writes, verify the other tenant's row remains unchanged.
- Relevant redacted server logs and test-run identifier.
- Pass/fail and any defect reference.

A test passes only when both the response and persisted database state prove isolation.

## Release gate

Do not describe Nexora as multi-tenant ready until:

1. Every required test above passes against the actual staging database and application adapter.
2. Independent review confirms RLS/grants and the service-role access paths.
3. All ticket, log, settings, knowledge-base, export, cache, notification, and background-job paths are tenant-scoped.
4. Existing single-tenant security and functional regressions pass.
5. Capacity, recovery, offboarding, and incident-response checks are completed.
6. A separate explicit approval is given for production migration, policy changes, secrets, and deployment.

**Current decision:** PR #20 remains Draft. No production SQL, Supabase configuration changes, policy changes, secrets changes, or deployment are authorized by this plan.
