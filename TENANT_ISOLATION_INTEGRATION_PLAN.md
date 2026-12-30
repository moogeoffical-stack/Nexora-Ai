# Tenant isolation integration plan (review draft)

## Status
Tenant access and data-access modules are validation helpers and are **not wired into `app.py`**. Multi-company selection support in the helper layer is not production authentication or isolation. Do not describe Nexora as multi-tenant ready until every integration and verification gate below is complete.

## Approved product behavior
- One verified Google OIDC identity may be a member of multiple companies.
- After login, show only the companies returned by the trusted server-side membership lookup.
- Automatically select only when exactly one active membership exists; otherwise require explicit company selection.
- Treat the submitted company ID as untrusted until it matches exactly one enabled membership for that issuer+subject.
- Derive role independently for the selected company. A person's role may differ between companies.
- On company switch, rebuild TenantContext and clear/partition tenant-specific session state and caches. Never carry the previous company's data or permissions into the next selection.

## Current blockers confirmed in the application
- Streamlit login currently uses a deployment-wide approved-email allowlist.
- The `company_members` row previously shared uses a Supabase `user_id` UUID. No verified mapping exists between that UUID and the Google OIDC `issuer + subject`. Never assume they are interchangeable.
- Ticket inserts omit `company_id`; existing public/anon ticket policy is INSERT-only.
- Ticket status updates filter by `ticket_id` only.
- Ticket and audit-log reads use a server-side Supabase key without tenant filters.
- Audit-log inserts do not attach trusted `company_id`.
- Gmail recipient and support webhook are deployment-wide settings, not tenant-owned destinations.
- Institution settings and Knowledge Base currently live in session state, not tenant-owned persisted records.

## Required integration sequence
1. **Identity mapping:** choose and review one identity model. Either authenticate through Supabase Auth and bind its verified user UUID to membership, or create a reviewed server-side mapping from exact Google OIDC issuer/subject to membership. Never equate an OIDC subject with a Supabase UUID without proof.
2. **Private membership lookup:** implement a server-only lookup that returns all active memberships for exact issuer+subject. The private identity-link table has unique (`issuer`, `subject`) and maps to one verified Supabase Auth `user_id`; `company_members` remains authoritative for multiple company memberships and per-company roles. The lookup must not accept a company ID from browser/session input as authorization.
3. **Company selection:** auto-select only a sole membership; for multiple memberships require an explicit selector. Revalidate selected company against trusted rows, fail closed for zero or duplicate matches, and derive the role from the selected row.
4. **Tenant context lifecycle:** resolve context after authentication on each Streamlit run (or from a safely validated server-side cache). On switch, rebuild context and clear/partition company-specific session state, caches, drafts, and loaded data.
5. **Ticket creation:** derive company_id only from trusted context and use the strict payload builder. Choose a server-side write path that preserves the existing INSERT-only public policy. Do not broaden anon permissions.
6. **Ticket updates and reads:** every update must include both trusted tenant and record-ID filters; every list/read must be tenant scoped. Verify returned rows belong to that tenant.
7. **Audit logs:** attach trusted company_id on insert and tenant-scope all reads.
8. **Settings and Knowledge Base:** persist records with tenant ownership and use strict role-specific helpers plus tenant-scoped queries. Session-state values are not authoritative institution configuration.
9. **Notifications:** replace global alert/webhook routing with tenant-owned verified destinations and idempotent dispatch. Keep secrets server-side and send minimum event data.
10. **Regression tests:** use at least two synthetic tenants and an identity belonging to both with different roles. Verify company selection, company switching, cross-tenant reads/updates, settings, KB, logs, and notification destinations are isolated.
11. **Release gate:** review schema, grants, RLS, and migration SQL separately; stage-test before production. Keep this PR Draft; do not change production policies, secrets, or data without explicit approval.

## Non-negotiable safety constraints
- Preserve anon INSERT-only ticket permissions; do not add anon SELECT, UPDATE, or DELETE.
- Never expose Supabase service-role/secret keys to the browser or client.
- Never trust customer-supplied tenant IDs, roles, company names, or membership rows.
- Never claim live banking access, human response, or multi-tenant isolation unless configured and independently verified.
- Passing pure helper tests does not prove database/RLS isolation.

## Completion criteria
Tenant isolation is complete only after identity mapping, multi-company selection, private membership lookup, all tenant-scoped data paths, tenant-specific notification routing, cache/session separation, and two-tenant database-backed tests are implemented and reviewed. Until then, retain the restricted existing application flow and describe tenant isolation as work in progress.
