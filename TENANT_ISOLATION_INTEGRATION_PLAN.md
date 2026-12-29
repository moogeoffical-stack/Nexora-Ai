# Tenant isolation integration plan (review draft)

## Status
Tenant access and data-access modules are pure validation helpers and are **not wired into `app.py`**. Do not describe Nexora as multi-tenant ready until every integration and verification gate below is complete.

## Current blockers confirmed in the application
- Streamlit login currently uses a deployment-wide approved-email allowlist.
- The `company_members` row previously shared uses a Supabase `user_id` UUID. No verified mapping exists between that UUID and the Google OIDC `issuer + subject` used by the current identity bridge. Never assume they are interchangeable.
- Ticket inserts omit `company_id`; existing public/anon ticket policy is INSERT-only.
- Ticket status updates filter by `ticket_id` only.
- Ticket and audit-log reads use a server-side Supabase key without tenant filters.
- Audit-log inserts do not attach trusted `company_id`.
- Gmail recipient and support webhook are deployment-wide settings, not tenant-owned destinations.
- Institution settings and Knowledge Base currently live in session state, not tenant-owned persisted records.

## Required integration sequence
1. **Identity mapping:** choose one identity model. Either authenticate through Supabase Auth and bind its verified user UUID to membership, or create a reviewed server-side mapping from exact Google OIDC issuer/subject to membership. Never equate an OIDC subject with a Supabase UUID without proof.
2. **Private membership lookup:** implement a server-only lookup returning exactly one enabled membership. It must not accept company IDs from browser/session input and must fail closed on zero, duplicate, disabled, or malformed rows.
3. **Tenant context lifecycle:** resolve context after authentication on each Streamlit run (or from a safely validated server-side cache); never trust caller-editable membership data in session state.
4. **Ticket creation:** derive company_id only from trusted context and use the strict payload builder. Choose a server-side write path that preserves the existing INSERT-only public policy. Do not broaden anon permissions.
5. **Ticket updates and reads:** every update must include both trusted tenant and record-ID filters; every list/read must be tenant scoped. Verify returned rows belong to that tenant.
6. **Audit logs:** attach trusted company_id on insert and tenant-scope all reads.
7. **Settings and Knowledge Base:** persist records with tenant ownership and use strict role-specific helpers plus tenant-scoped queries. Session-state values are not authoritative institution configuration.
8. **Notifications:** replace global alert/webhook routing with tenant-owned verified destinations and idempotent dispatch. Keep secrets server-side and send minimum event data.
9. **Regression tests:** run unit and database-backed tests with two synthetic tenants sharing ticket/document identifiers. Verify cross-tenant reads, updates, settings, KB, logs, and notification destinations are denied.
10. **Release gate:** review schema, grants, RLS, and migration SQL separately; stage-test before production. Keep this PR Draft; do not change production policies, secrets, or data without explicit approval.

## Non-negotiable safety constraints
- Preserve anon INSERT-only ticket permissions; do not add anon SELECT, UPDATE, or DELETE.
- Never expose Supabase service-role/secret keys to the browser or client.
- Never trust customer-supplied tenant IDs, roles, company names, or membership rows.
- Never claim live banking access, human response, or multi-tenant isolation unless configured and independently verified.
- Passing pure helper tests does not prove database/RLS isolation.

## Completion criteria
Tenant isolation is complete only after identity mapping, private membership lookup, all tenant-scoped data paths, tenant-specific notification routing, and two-tenant database-backed tests are implemented and reviewed. Until then, retain the restricted existing application flow and describe tenant isolation as work in progress.
