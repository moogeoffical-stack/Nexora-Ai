# Server-only OIDC membership lookup — design note

**Status: proposal only.** This document is not a migration and must not be run as SQL. No Supabase project settings, schemas, grants, tables, policies, or secrets were changed.

## Goal

Resolve one already-authenticated OIDC identity to exactly one enabled Nexora company membership. The browser must never choose its own company, role, issuer, subject, or enabled state.

## Preferred lookup shape for review

If the project confirms that a dedicated `api` schema is exposed through the Supabase Data API, consider one narrowly scoped RPC function in that schema:

- Function accepts only `p_issuer` and `p_subject` from the trusted server-side OIDC identity.
- It performs an exact match against `private.company_oidc_memberships`.
- It returns only the minimum required fields: `company_id`, `role`, and `enabled`; it must not return membership IDs, emails, or unrelated company data.
- It returns no row for an unknown identity. The application rejects missing, duplicate, disabled, malformed, or unexpected results.
- It must not accept `company_id`, `role`, `enabled`, or identity values from browser/session-state input.
- Prefer **SECURITY INVOKER**, not SECURITY DEFINER. The server calls the RPC using the service-role key; the function then runs with that role's permissions. The existing private table grant should be limited to SELECT for service_role.
- Revoke function EXECUTE from `PUBLIC`, `anon`, and `authenticated`; grant EXECUTE only to `service_role`. Verify effective privileges, including inherited/default privileges and any pre-existing grants.
- Grant only the schema usage required for the server role. Do not broaden client roles.
- Fully qualify the private table name in the function body. Avoid dynamic SQL and avoid returning arbitrary query results.

This is a design candidate, not an assertion that the current project exposes an `api` schema or that this RPC can currently be called. Confirm the actual Supabase exposed-schema configuration and role grants before selecting this route. If that cannot be confirmed, use a separately reviewed server-only database connection or trusted backend instead; do not expose the `private` schema just to make the lookup work.

## Application-side fail-closed rules

1. Validate the OIDC token through the established authentication flow; use the authenticated server-side issuer and subject only.
2. Require exact configured issuer equality before membership lookup.
3. Require exactly one returned membership, `enabled is true`, an allowed role (`owner`, `admin`, or `agent`), and a valid company UUID.
4. Treat timeout, database error, malformed data, zero rows, or multiple rows as access denied.
5. Construct the sealed tenant context only after all checks pass.
6. Do not fall back to the old global company/session-state selection if tenant resolution fails.

## Required review and tests before app wiring

- Inspect actual Supabase exposed schemas, grants, default privileges, table RLS, and service-role usage in the target project.
- Confirm the RPC is not executable by `anon`, `authenticated`, or `PUBLIC`; test those roles explicitly.
- Confirm exact issuer + subject matching, unknown identity, disabled membership, duplicate/malformed results, and database failure all fail closed.
- Confirm an identity for company A cannot resolve or read company B.
- Add owner-controlled provisioning and audit controls; no self-enrollment.
- Only after separate approval, design the tenant filters for every ticket, log, settings, KB, export, alert, webhook, cache, and background-job path.

## Explicit non-goals

This lookup alone does **not** provide multi-tenant isolation. Existing ticket and log records do not yet have trusted company ownership, and existing read/update paths still require tenant scoping. Do not onboard multiple companies or claim multi-tenant readiness until those paths and their integration tests are complete.
