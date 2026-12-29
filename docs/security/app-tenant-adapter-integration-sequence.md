# App Tenant-Adapter Integration Sequence

Date: 2026-12-29
Status: branch-only implementation sequence; design guidance only.

## Goal

Replace unscoped tenant-owned database and notification calls in `app.py` with one fail-closed adapter. This document does not activate multi-tenant behavior and does not authorize database or production changes.

## Phase 0 — prerequisites (stop until approved)

- Confirm a server-validated identity and exact issuer/subject membership lookup.
- Confirm the private membership lookup mechanism, effective grants, and default privileges with the project administrator.
- Review a tenant-ownership migration and a trusted write mechanism for tickets/logs.
- Establish an isolated staging Supabase project, synthetic identities, synthetic data, and test-only notification sinks.
- Obtain separate approval for any staging schema or policy changes. Production changes require their own separate approval.

If any prerequisite is missing, tenant-owned operations must not be partially switched over.

## Phase 1 — one application context boundary

At the authenticated request boundary:

1. Read identity only from the server-validated authentication session.
2. Resolve exactly one enabled membership through the approved server-only lookup.
3. Build a resolver-issued sealed `TenantContext`.
4. Deny before database or notification network calls when identity, membership, role, or context is invalid.
5. Never derive tenant ownership from `st.session_state.company_name`, form fields, request payloads, email domains, or record IDs.

Do not assume Google OIDC subject equals Supabase Auth UID.

## Phase 2 — adapter-only data access

Create one adapter interface that accepts `TenantContext`, never a caller-supplied bare company ID. Route all tenant-owned paths through it:

- Ticket creation: allowlisted fields plus context-derived ownership.
- Ticket status update: ticket ID AND context-derived company ID; allowlisted status fields; verify exactly one returned row including company ID.
- Ticket list/read: mandatory context-derived company filter.
- Audit-log write: preserve existing sensitive-data masking; attach trusted ownership through the reviewed write mechanism.
- Audit-log list/read: mandatory context-derived company filter.
- Settings and knowledge base: persist and retrieve only under trusted tenant scope before treating them as tenant-owned.
- Gmail/webhook events and retries: load event and destination under the same tenant context; never route from display organization text.

No fallback to the old unscoped server-key path is allowed when context or adapter access fails. Fail closed.

## Phase 3 — historical data and compatibility

- Do not infer historical ticket/log ownership from organization display labels.
- Keep unverified historical rows quarantined/unassigned until a separately reviewed, evidence-backed process exists.
- Preserve current masking, prompt-injection controls, anon INSERT-only ticket permissions, and existing verified single-tenant behavior.
- Do not grant anon SELECT, UPDATE, or DELETE.
- Do not switch production traffic or credentials as part of this branch-only phase.

## Phase 4 — staging verification

Use only synthetic tenant A/B identities and records. Include:

- Missing, malformed, disabled, duplicate, wrong-issuer, and revoked membership.
- Tenant A attempting to list/read/update tenant B records using a known shared record ID.
- Ticket and audit-log create/list/read/update scope.
- Settings, knowledge-base, cache, background-job, export, and search scope.
- Gmail/webhook destination isolation, retries, and failure handling.
- Concurrent requests and regression tests for existing single-tenant features.
- Confirmation that invalid context is rejected before any network request.

Record expected/actual outcomes, returned row counts, persisted synthetic state, and redacted logs. A passing in-memory helper test is not a substitute for staging integration tests.

## Release gates

Do not claim multi-tenant readiness until every tenant-owned path is adapter-only, staging negative tests pass, grants/RLS are independently reviewed, operational recovery/offboarding are tested, and capacity requirements are validated.

Keep PR #20 Draft. Do not merge, run SQL, change Supabase policies/grants/secrets, or deploy without separate explicit approval.
