# Tenant Data Adapter and Notification Contract Review

**Date:** 2026-12-30  
**Branch:** `security/tenant-isolation-implementation`  
**Status:** static code and synthetic-test review only. No database or live notification operation was performed.

## Reviewed scope

- `tenant_data_access.py` and `tests/test_tenant_data_access.py`
- `tenant_postgrest_adapter.py` and `tests/test_tenant_postgrest_adapter.py`
- `tenant_notification_access.py` and `tests/test_tenant_notification_access.py`

## Positive findings

### Data access builders
- Tenant filters derive `company_id` only from a resolver-issued `TenantContext`; caller-supplied `company_id` is rejected.
- Record filters combine the trusted tenant filter with a validated record identifier.
- Ticket insert and status-update bodies are allowlisted; ownership and record identifiers are not accepted in update bodies.
- Audit-log inserts require the exact expected fields and attach trusted tenant ownership.
- Settings and Knowledge Base helper contracts enforce owner/admin write restrictions, field allowlists, and published-only agent retrieval.

### PostgREST adapter
- Ticket and audit-log reads always send a tenant equality filter and verify every returned row's `company_id` before returning it.
- Ticket updates combine tenant and ticket-ID filters and require exactly one returned row matching tenant, ticket ID, and requested status values.
- Inserts attach tenant ownership from context and verify the returned representation.
- HTTP errors and malformed response shapes fail closed.
- Network-mocked tests cover cross-tenant returned rows, shared record IDs, missing/extra rows, invalid contexts, and malformed IDs.

### Notification contract
- The pure dispatch-plan builder checks both event and destination ownership against the active context.
- It requires an enabled destination, approved event type/channel, bounded identifiers, idempotency key, and a tenant-prefixed secret reference.
- The output omits customer payload, recipient, webhook URL, and credentials.
- Synthetic tests cover cross-tenant event/destination attempts, disabled destinations, unsupported events, invalid secret references, and same-record-ID tenant confusion.

## Important limits

These modules are **not live integrations**:
- The adapter has no approved production credential provisioning or verified Supabase schema/ownership contract.
- The notification builder does not fetch events/destinations, retrieve secrets, send email/webhooks, or implement durable idempotent delivery. Its caller must first load both records through a trusted tenant-scoped server-side path.
- Settings and Knowledge Base helpers do not prove that corresponding production tables exist or that their schema, grants, RLS, lifecycle, and retention semantics are approved.
- Synthetic tests and mocked PostgREST responses do not prove database-enforced tenant isolation or effective Supabase grants/RLS.
- Existing `app.py` paths remain unscoped and are not wired to these helpers.

## Decision

No live wiring or speculative schema change is justified. Keep the current adapter modules as isolated groundwork until the OIDC-to-Supabase Auth mapping, actual membership schema, server-only lookup transport, tenant-owned data schema, and least-privilege database controls are independently verified and approved.

Before any activation, add staging tests against a separate Supabase project with synthetic tenants A/B, including known cross-tenant ticket IDs, log IDs, settings/KB documents, destination IDs, concurrent sessions, membership revocation, and notification retries.

## Safety boundary

No SQL was run; no Supabase schema, grants, RLS, policies, secrets, or production records were changed; no real notification was sent; no deployment or `main` change was made. PR #20 must remain Draft and unmerged. Do not claim multi-tenant readiness or onboard another institution based on these contract tests.
