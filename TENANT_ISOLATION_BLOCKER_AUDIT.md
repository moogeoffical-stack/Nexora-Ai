# Nexora AI — tenant isolation blocker audit

Date: 2026-12-28
Branch: security/tenant-isolation-implementation
Status: audit only; NOT production-ready.

## Confirmed implementation gaps

1. Google OIDC gate verifies a logged-in identity, verified email, stable subject, and owner allowlist. It does not resolve a company membership or role.
2. The existing Supabase `company_members.user_id` is a Supabase Auth UUID. It has not been securely linked to the Google OIDC subject. Do not equate the two or authorize by email alone.
3. `save_ticket_to_cloud` inserts a ticket without a trusted `company_id`. It currently uses the public/anon key and relies on the narrow existing INSERT policy.
4. `update_ticket_delivery` updates by `ticket_id` only, using a server-side secret key.
5. `load_cloud_tickets` reads ticket rows without a tenant predicate, using a server-side secret key.
6. `save_interaction` writes logs without a trusted `company_id`.
7. `load_cloud_audit_logs` reads logs without a tenant predicate, using a server-side secret key.
8. `st.session_state.company_name` is display/session state, not an authorization boundary. It must never select a tenant.
9. Existing tickets/logs have no `company_id`; ownership cannot safely be guessed from editable organization-name text.

## Required implementation sequence

1. Approve and create a private, server-only OIDC-subject-to-company membership mapping. Provisioning must be owner-controlled; no self-enrollment.
2. Add nullable `company_id` columns and tenant indexes to tickets/logs only after reviewing a migration. Do not backfill legacy rows until provenance proves ownership.
3. Resolve the authenticated OIDC issuer+subject to exactly one enabled company membership on the server. Unknown, disabled, or ambiguous mappings must stop the request.
4. Centralize every service-role database operation behind an authorization context that carries immutable `company_id` and role. Require company filters on all reads, updates, and deletes; attach company_id on writes. Never accept tenant IDs from user input.
5. Preserve anonymous ticket creation only if a safe, institution-bound tenant assignment can be enforced. Until then, do not silently add a client-supplied company_id or broaden anon permissions.
6. Convert organization settings and knowledge-base configuration from session-only values into tenant-owned persisted records before onboarding additional institutions.
7. Add automated tests with two synthetic tenants and prove cross-tenant reads and updates fail, including guessed ticket IDs. Test unknown/disabled users, role restrictions, and anonymous permissions.
8. Only after review and staging tests, plan a separately approved production migration and deployment.

## Explicit no-go items

- Do not merge this branch into main yet.
- Do not run SQL in production or change RLS policies as part of this audit.
- Do not disable or weaken existing RLS.
- Do not grant anon SELECT, UPDATE, or DELETE on tickets/logs.
- Do not use company name, email domain, form values, or query parameters as tenant identity.
- Do not claim multi-tenant isolation until database schema, all application access paths, and cross-tenant tests pass.

## Existing integrations to preserve

The current app code still contains the optional eBay Browse API integration (Sandbox/Production selection, OAuth client-credentials flow, Browse search, and listing presentation). This audit does not modify it. Gmail alerts, ticket creation, and support handoff must be regression-tested after the tenant boundary is implemented.
