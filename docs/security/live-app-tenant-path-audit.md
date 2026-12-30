# Live App Tenant-Path Audit

Date: 2026-12-30
Branch: `security/tenant-isolation-implementation`
Status: repository code review only; no runtime, database, or production changes.

## Purpose

Record the currently active Supabase access paths in `app.py` that must be replaced or explicitly kept single-tenant before any multi-company onboarding. This is a source-code audit, not proof of live Supabase grants, policies, or deployed runtime configuration.

## Confirmed active paths

The following findings were verified against the branch version of `app.py` during this review.

| Function / area | Approx. lines | Current behavior | Tenant-isolation blocker |
|---|---:|---|---|
| `save_ticket_to_cloud` | 866–895 | Inserts into `nexora_tickets` using the publishable/anon key; payload includes `organization_name` from the ticket display field. | No trusted `company_id` is attached. Keep the existing anon INSERT-only permission; do not solve this by granting anon reads/updates. A separately reviewed trusted write/ownership mechanism is required. |
| `update_ticket_delivery` | 1016–1057 | PATCHes by `ticket_id` alone using the server-side read key; verifies one returned row and status values. | No `company_id` filter or returned ownership check. A known ticket ID is not proof of tenant ownership. |
| `load_cloud_tickets` | 1061–1085 | GETs recent ticket rows with no company filter using the server-side read key. | Can expose rows across companies if the key has broad table access. |
| Ticket creation and external notification | 1219–1289 | Uses `st.session_state.company_name` as the organization label; may send configured Gmail alert and optional webhook event. | Display/session-state company name is not trusted tenant identity. Multi-tenant notification routing must load event and destination under a resolver-issued tenant context. |
| `save_interaction` | 1295–1338 | Inserts audit logs with `company_name`, query, and response using the publishable/anon key. | No trusted `company_id` ownership is attached. Preserve sensitive-data masking and current permissions. |
| `load_cloud_audit_logs` | 1340–1378 | GETs audit history with the server-side read key and no company filter. | Can expose logs across companies if the key has broad table access. |
| UI/session company label | e.g. 449, 485, 1219, 1299, 1538, 1841 | Uses `st.session_state.company_name` for display and prompt context. | It is display metadata only and must never become an authorization boundary. |
| Institution settings and Knowledge Base | 2231–2279 | The settings form writes `company_name`, `company_context`, and `knowledge_base` to `st.session_state`; upload also loads KB text into session state. UI reports settings saved for this session. | No persistent tenant-owned settings/KB table or trusted `company_id` path is present in this app code. These values are session-local, not a multi-tenant institutional configuration store. Do not create assumed tables or route them through adapters until schema and retention requirements are approved. |

Line numbers are approximate and may move as the file changes. Re-check the named functions before implementation.

## Required replacement sequence

1. Complete the exact Google OIDC issuer + subject to Supabase Auth user mapping through a reviewed server-only lookup. Do not equate Google `sub` with `auth.users.id`, and do not infer the mapping from email or display name.
2. Resolve an enabled `company_members` row and derive `company_id` plus role from that trusted membership. Require explicit company selection for multiple memberships and revalidate the selection.
3. Create a single authenticated application boundary that fails closed before any tenant-owned database or notification request.
4. Route ticket insert, list, status update, audit-log insert/read, settings, Knowledge Base, and notification event/destination/retry paths through adapters that accept only the resolver-issued tenant context.
5. Add independently reviewed database ownership support and grants/RLS. Do not weaken anon INSERT-only ticket access.
6. Quarantine historical ticket/log rows whose tenant ownership cannot be independently proven. Do not backfill from `organization_name` or `company_name`.
7. Validate with an isolated staging Supabase project and synthetic tenant A/B records, including attempts to read or update the other tenant's known record IDs.

## Current release decision

- Tenant resolver and adapter modules remain groundwork and are not wired into `app.py`.
- Existing ticket/log paths above remain unscoped and are not safe for multi-tenant activation.
- The read-only metadata inspection SQL has not been run against Supabase; live schema, constraints, grants, RLS, and lookup transport remain unverified.
- Do not expose the `private` schema, enable broad Data API exposure, or add client-role privileges as a shortcut.
- Do not claim multi-tenant readiness, onboard additional companies, deploy, run SQL, or change production configuration based on this audit.
- Keep PR #20 Draft and unmerged pending the separate verification and approval gates.


## Settings and Knowledge Base findings

A focused review of the Institution Settings & Knowledge Base tab (approximately lines 2231–2279) confirmed that the form stores `company_name`, `company_context`, and `knowledge_base` in Streamlit session state. Uploaded `.txt`/`.md` content is also loaded into session state. The success message explicitly says the profile was saved for the current session. No persistent settings or Knowledge Base table/API path was found in this `app.py` review.

The tenant settings and Knowledge Base payload/filter builders in `tenant_data_access.py` are therefore contract helpers only. There is no verified live table name, column contract, lifecycle, or database policy to target. Do not guess a table name or wire these helpers to production. Before persistence is implemented, define and review the schema, owner/admin/agent permissions, published-versus-draft retrieval rules, document update/delete semantics, versioning, and tenant A/B staging tests.
