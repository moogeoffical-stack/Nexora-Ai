# Tenant isolation implementation acceptance matrix

**Status: planning and review artifact only.** This matrix does not wire application code, execute SQL, change Supabase configuration, or authorize production rollout.

## Gate 0 — identity and membership

| Requirement | Current evidence | Acceptance evidence still required |
|---|---|---|
| Authenticated issuer + subject | Pure issuer helper and resolver unit tests exist | Verify deployed Streamlit version and actual server-side claims without logging tokens |
| Exact issuer pin | Optional `expected_issuer` check exists in the auth gate | Configure only after separate review; test correct and incorrect issuer in staging |
| Unique enabled membership | Resolver requires exactly one enabled issuer+subject row | Implement reviewed server-only lookup; verify missing, duplicate, disabled, malformed, and timeout cases against staging |
| Owner-controlled provisioning | Runbook drafted | Implement protected provisioning process, dual approval, audit, disable/revoke and recovery controls |
| Company identity | Draft schema references `public.companies(id)` | Confirm table/key exists and approve schema/ownership migration |

**Gate result today: NOT READY.** The app has no live membership lookup and the resolver is not wired into `app.py`.

## Gate 1 — tenant-owned data model

| Data area | Current audit finding | Required implementation |
|---|---|---|
| Tickets | Current insert uses anon key and has no trusted company ID | Reviewed ownership migration and trusted server-side insert path; preserve anon INSERT-only protections |
| Ticket status | Server-side update filters by ticket ID only | Filter by ticket ID AND trusted company ID; allowlist status fields; verify exactly one returned row |
| Ticket listing | Server-side list has no tenant filter | Require resolver context and tenant filter on every query |
| Interaction/audit logs | Insert uses display/session company name; reads are unscoped | Trusted company ID on insert and tenant-scoped reads |
| Institution settings | Session-state only | Persist under immutable company ID; enforce role checks |
| Knowledge base | Session-state only | Persist under immutable company ID; tenant-scoped retrieval and writes |
| Search and exports | No complete tenant boundary verified | Scope queries, exports, downloads and generated artifacts by tenant |
| Cache and background jobs | No complete tenant boundary verified | Namespace by immutable tenant ID and scope every job/event |

**Gate result today: NOT READY.** Existing tickets/logs do not contain trusted tenant ownership; do not infer it from organization labels.

## Gate 2 — notification and external integrations

| Integration | Current audit finding | Required implementation |
|---|---|---|
| Gmail alerts | One configured support recipient; company label comes from session state | Tenant-owned event/outbox, approved tenant destination, deduplication and retry scoped by tenant |
| Support webhook | Real ticket event uses display organization data | Tenant-specific approved destination selected from trusted server-side configuration |
| eBay / commerce | Optional integration exists; no tenant credential/config isolation established | Separate per-tenant config and secrets handling before multi-company activation |

**Gate result today: NOT READY.** Do not route company data using a display name or browser/session field.

## Gate 3 — mandatory negative tests

Use synthetic data only. Create two tenants (A and B), two distinct identities, and deliberately reuse the same synthetic ticket ID in both tenants.

- A cannot list, search, read, update, delete, or export B's records.
- A cannot change B's ticket status even when A knows the exact ticket ID.
- A cannot read B's logs, settings, knowledge base, or customer session context.
- A cannot trigger, inspect, retry, or redirect B's email/webhook events.
- Missing, malformed, wrong-issuer, disabled, duplicate, revoked, and role-escalated memberships deny access.
- Anonymous and authenticated client roles cannot read protected membership, ticket, or log data.
- Concurrent requests for A and B never share tenant state, cache entries, or destinations.
- Existing single-tenant ticket, Gmail, webhook, security, multilingual, and commerce regressions still pass.

These must be real staging integration tests against the chosen database/auth adapter. In-memory helper tests alone do not satisfy this gate.

## Gate 4 — capacity, operations, and release

- Define measurable p50/p95/p99 latency, error-rate, queue-delay, and database-connection targets before testing.
- Run staged load and soak tests with a 1,000-tenant dataset and concurrent activity.
- Verify per-tenant quotas, bounded concurrency, timeouts, idempotency, retry behavior, and cache isolation.
- Review backups, restore, data export/deletion, offboarding, retention, incident response, and audit evidence.
- Obtain independent security review and explicit approval for production SQL, RLS/policy changes, secrets, deployment, and real-company onboarding.

**Gate result today: NOT READY.** 1,000+ tenants remains a future capacity target, not a present capability claim.

## Latest branch verification evidence — 2026-12-29

- Latest observed PR head before this evidence note: `426f4b01e5df1eb100463ef26ed97ca8e4b84589`.
- GitHub Actions workflow `Nexora Python checks`, run `52470386433`, completed successfully.
- Python syntax check and unit/regression test step both succeeded; job log reports **84 tests passed**.
- This run validates the Python code/tests present at that commit. The latest notification-routing contract is documentation-only and does not itself add executable tests.
- These are repository CI results, not live Supabase/PostgREST, staging, RLS, grants, notification-delivery, or cross-tenant integration evidence.

The successful CI run does not change any gate above from NOT READY.

## Current release decision

Keep PR #20 Draft. Do not merge or deploy. Do not run the draft membership SQL. Do not change Supabase RLS, grants, exposed schemas, secrets, or production records without separate explicit approval. Do not claim Nexora is multi-tenant production-ready until every applicable gate is implemented and independently verified.
