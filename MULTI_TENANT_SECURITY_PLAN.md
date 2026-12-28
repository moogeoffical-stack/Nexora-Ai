# Nexora AI multi-tenant security implementation plan

## Status
Planning only. This branch intentionally does not change production application behavior or the Supabase database.

## Verified current state (2026-12-28)
- `companies`: columns `id, name, owner_user_id, created_at`; RLS is currently OFF.
- `company_members`: columns `id, company_id, user_id, role, created_at`; RLS is ON.
- `nexora_logs`: columns `id, company_name, user_query, ai_response, created_at`; no `company_id`; RLS is ON.
- `nexora_tickets`: columns `id, ticket_id, created_at, organization_name, priority, customer_issue, delivery_status, email_status`; no `company_id`; RLS is ON.
- `company_members` has a unique constraint on (`company_id, user_id`) and role check for owner/admin/agent.
- Current policies include a `company_members` INSERT policy with no explicit WITH CHECK expression. This must be corrected only after the intended invitation/owner workflow is designed.
- Existing `companies` policies are present but inactive while RLS is OFF.
- `private.is_company_member(uuid)` and `private.is_company_owner(uuid)` are SECURITY DEFINER SQL functions with empty search_path; EXECUTE is granted to authenticated and postgres, not anon.
- Current Streamlit code uses a server-side Supabase secret/service-role key for cloud reads. Such a key bypasses RLS, so every server-side operation must enforce tenant scope in trusted application code or use a properly designed user-JWT/RPC boundary.
- Current ticket and log read/update operations are not tenant-filtered. Organization name is editable in the UI and is not a trustworthy tenant identifier.
- Google OIDC access gate verifies an allowlisted email and stable OIDC subject, but does not yet map that subject to a company membership.

## Non-negotiable safety requirements
1. Do not expose service-role/secret keys or place them in Git.
2. Do not add anon SELECT access to tickets, logs, memberships, or company records.
3. Do not rely on editable `company_name`, `organization_name`, or user-supplied tenant IDs for authorization.
4. Resolve the tenant from the verified OIDC `sub` and an active database membership.
5. Scope every ticket/log insert, select, and update by the resolved tenant ID.
6. Preserve existing ticket IDs and legacy records. Do not guess which company owns historical rows.
7. Do not enable `companies` RLS until matching policies and all application paths are ready.
8. Do not claim tenant isolation until cross-tenant negative tests pass.

## Required implementation phases
### Phase 1 — Identity and membership
- Add a server-side identity accessor returning only verified OIDC `sub` and verified email after the existing fail-closed gate.
- Define membership lifecycle (owner bootstrap, invitation, acceptance, removal) before tightening INSERT/UPDATE/DELETE policies.
- Ensure a user cannot self-assign owner/admin or add themselves to an arbitrary company.
- Review SECURITY DEFINER function ownership, volatility, argument types, grants, and fully-qualified object references.

### Phase 2 — Schema migration (draft only; not yet executable)
- Add nullable `company_id` foreign keys to `nexora_tickets` and `nexora_logs`.
- Determine the one legitimate legacy company for existing rows using verified provenance; do not automatically assign all rows based only on organization display text.
- Add indexes for tenant-scoped access.
- Keep columns nullable during a staged backfill; make NOT NULL only after all rows are accounted for and application writes always include company_id.
- Consider tenant-scoping organization KB/settings and integration credentials before onboarding external companies.

### Phase 3 — Application enforcement
- Resolve company membership from verified OIDC `sub` on every server session.
- Remove editable organization name as an authorization input; keep it display-only.
- Add tenant_id/company_id to ticket creation and audit-log writes.
- Add mandatory tenant filters to ticket reads, log reads, and ticket status updates.
- Reject requests when identity has no active company membership or when a requested record belongs to another tenant.
- Keep service-role use server-side only; prefer a narrowly scoped RPC or user-JWT/RLS design if feasible.

### Phase 4 — RLS and membership policies
- Enable RLS on `companies` only after policies are validated.
- Replace the unqualified membership INSERT policy with a constrained owner/admin invitation flow or server-only RPC.
- Ensure members can read only their own membership rows and permitted company data.
- Ensure owner/admin management actions cannot alter or delete an owner unexpectedly.
- Avoid recursive RLS by using carefully reviewed SECURITY DEFINER helpers with fixed search_path and restricted EXECUTE grants.

### Phase 5 — Verification before release
- Company A can read only A tickets/logs.
- Company B can read only B tickets/logs.
- A cannot update B ticket status, even with a known ticket_id.
- No unauthenticated/anon read is possible.
- A user with no membership is denied.
- A user cannot self-enroll or promote themselves.
- Existing Nexora tickets/logs remain accounted for and accessible only to their verified tenant.
- Existing login, ticket creation, Gmail alert, webhook integration, and security self-tests remain functional.

## Current release decision
NOT READY for multi-company production. This document is a planning artifact only. No SQL migration has been applied, no RLS policy has been changed, and no production records have been modified.
