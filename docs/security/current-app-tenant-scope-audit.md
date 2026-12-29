# Current App Tenant-Scope Audit

Date: 2026-12-29
Status: branch-only audit; no application wiring or production changes.

## Scope reviewed

Reviewed the current `app.py` ticket creation, delivery update, ticket listing, audit-log write/read, notification dispatch, dashboard views, and institution settings paths on `security/tenant-isolation-implementation`.

## Findings

| Function/path | Current behavior | Tenant-isolation blocker |
|---|---|---|
| `check_and_create_ticket` | Builds ticket metadata using `st.session_state.company_name`; calls the existing cloud insert, email, status update, and optional webhook functions. | Session-state organization label is display data, not authenticated company ownership. |
| `save_ticket_to_cloud` | Inserts through the public/anon Supabase key and does not attach a trusted `company_id`. | Cannot establish authenticated tenant ownership. Preserve existing INSERT-only anon policy; do not broaden it. |
| `update_ticket_delivery` | Uses a server-side key and filters by `ticket_id` only. | A known ticket ID is not authorization; update must include the resolver-derived company filter. |
| `load_cloud_tickets` | Uses a server-side key and lists tickets without a tenant filter. | Can return records across organizations if multiple organizations share the table. |
| `save_interaction` | Writes masked logs using `company_name` from session state and no trusted `company_id`. | Organization text cannot be used as an ownership boundary. |
| Feedback actions | Helpful/needs-review actions call `save_interaction`. | Feedback audit records inherit the same missing trusted tenant ownership. |
| Database write test | The dashboard's test button calls `save_interaction` to write a test log. | Test writes also need an approved tenant-scoped write path; a successful write alone does not prove isolation. |
| `load_cloud_audit_logs` | Uses a server-side key and lists audit logs without a tenant filter. | Can return audit records across organizations if multiple organizations share the table. |
| Audit dashboard | Displays the result of `load_cloud_audit_logs`; ticket dashboard displays `load_cloud_tickets`. | Both display paths depend on currently unscoped server-key reads. |
| Gmail notification | Sends after the existing ticket insert; the notification is based on the ticket object and configured destination. | Dispatch needs a tenant-scoped event and a server-controlled destination before multi-tenant use. |
| Optional support webhook | Sends `ticket_id`, issue details, and `organization` from `st.session_state.company_name`. | Editable organization text is not a trusted tenant identity or destination-routing key. |
| Institution profile and Knowledge Base | Organization name, policy/context, and Knowledge Base are saved in Streamlit session state only. | They are not persisted as tenant-owned records; session state is not a durable company boundary and must not select authorization scope. |
| Transcript export | Exports the current session's conversation transcript. | Keep it session-local unless a separately authorized tenant-scoped export is designed; never mix transcripts across tenants. |

## Required safe architecture

1. Resolve a server-validated identity to exactly one enabled, owner-provisioned membership and obtain a sealed `TenantContext`.
2. Reject missing or invalid context before any tenant-owned database request, export, or notification dispatch.
3. Use the context-derived `company_id` for every ticket/log insert, list, read, and update.
4. Persist institution settings and Knowledge Base records with trusted tenant ownership before offering durable multi-company configuration.
5. Store notification events and destinations under trusted tenant ownership; dispatch only after loading them through the same tenant-scoped adapter.
6. Verify update responses contain exactly the intended record, tenant, and requested values.
7. Keep organization names as display metadata only.

## Do not do

- Do not wire the current app paths to tenant helpers until the trusted identity-to-membership lookup and database ownership design are approved and verified.
- Do not assume Google OIDC `sub` equals Supabase Auth `auth.uid()`.
- Do not infer ownership of historical rows from `organization_name` or `company_name`.
- Do not add anonymous SELECT, UPDATE, or DELETE permissions.
- Do not run the draft SQL, change Supabase policies/secrets, merge this PR, or claim multi-tenant readiness.

## Verification still required

Use synthetic tenant A/B records and a staging environment only after the identity bridge and database ownership mechanism are separately approved. Tests must cover shared known ticket IDs, list/read/update isolation, audit-log and feedback isolation, settings/Knowledge Base isolation, alert destination isolation, missing-context rejection before network access, safe export behavior, and preservation of current single-tenant security regressions.

This audit records current blockers; it does not implement tenant isolation or authorize production changes.
