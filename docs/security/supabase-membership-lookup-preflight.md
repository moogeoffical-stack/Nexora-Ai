# Supabase membership lookup preflight — repository evidence

**Status: blocked pending project-side verification.** This is a branch-only review note. No Supabase project was queried or changed, no SQL was executed, and no credentials or policies were changed.

## What was checked

- The PR branch contains `supabase/drafts/20261228_company_oidc_memberships.sql`.
- The draft creates `private.company_oidc_memberships` and declares a foreign key to `public.companies(id)`.
- The repository does not contain `supabase/config.toml` at the expected path on the PR branch (GitHub returned not found).
- A repository code search on the default branch did not locate a `create table public.companies` declaration. This is not proof that the table is absent; it may be managed outside this repository or defined under a different migration/path.
- No repository evidence establishes which schemas are exposed through the target Supabase Data API, the effective grants/default privileges, or whether the proposed server-only lookup route is callable.

## Decision

Do **not** execute the draft SQL and do **not** wire the application to the proposed lookup yet.

Before choosing an adapter, an authorized project administrator must verify, without exposing credentials:

1. Whether `public.companies` exists and whether `id` is a UUID primary/unique key suitable for the foreign key.
2. The actual Data API exposed-schema configuration and whether a dedicated RPC schema is already configured.
3. Effective schema/table/function privileges for `service_role`, `anon`, and `authenticated`, including default privileges.
4. Whether the private membership table can remain inaccessible to client roles and be queried only by a reviewed server-side mechanism.
5. The ownership/provisioning process for membership rows, including disable, revoke, transfer, and recovery.

If these facts cannot be confirmed, keep the membership resolver isolated and fail closed. Do not expose the `private` schema merely to make PostgREST access convenient.

## Safety boundary

This review does not establish live Supabase configuration or multi-tenant readiness. Existing ticket/log paths remain unscoped as documented in the other audits. Preserve the current anon INSERT-only ticket permissions; do not add public reads or updates. Production SQL, RLS/policy changes, secrets, and deployment require separate explicit approval.
