# Supabase membership lookup preflight — repository evidence

**Status: blocked pending project-side verification.** This is a branch-only review note. No Supabase project was queried or changed, no SQL was executed, and no credentials or policies were changed.

## What was checked

- The PR branch contains `supabase/drafts/20261228_company_oidc_memberships.sql`.
- **Correction to the earlier wording in this note:** the current draft creates `private.company_oidc_memberships` and its `user_id` foreign key references `auth.users(id)`. It does **not** declare a foreign key to `public.companies(id)`.
- The draft's lookup design joins `private.company_oidc_memberships.user_id` to `public.company_members.user_id`; the actual column types, foreign-key constraints, and membership semantics in the live project still require verification.
- The user-shared Supabase Table Editor view previously showed that `public.company_members` exists with columns `id`, `company_id`, `user_id`, and `role`. That observation does not establish the columns' data types, constraints, effective grants, or RLS behavior.
- The repository does not contain `supabase/config.toml` at the expected path on the PR branch (GitHub returned not found).
- A repository code search on the default branch did not locate a `create table public.companies` declaration. This is not proof that the table is absent; it may be managed outside this repository or defined under a different migration/path.
- No repository evidence establishes which schemas are exposed through the target Supabase Data API, the effective grants/default privileges, or whether the proposed server-only lookup route is callable.

## Decision

Do **not** execute the draft SQL and do **not** wire the application to the proposed lookup yet.

Before choosing an adapter, an authorized project administrator must verify, without exposing credentials:

1. Whether `auth.users(id)` and `public.company_members.user_id` are both UUIDs and whether the latter references the former as intended.
2. The actual `public.company_members` column types, the `company_id` target/key, role values, uniqueness rules, and active/disabled membership semantics.
3. The actual Data API exposed-schema configuration and whether a dedicated server-only lookup route is already configured.
4. Effective schema/table/function privileges for `service_role`, `anon`, and `authenticated`, including default privileges.
5. Whether the private membership table can remain inaccessible to client roles and be queried only by a reviewed server-side mechanism.
6. The ownership/provisioning process for identity links and company memberships, including disable, revoke, transfer, and recovery.

If these facts cannot be confirmed, keep the membership resolver isolated and fail closed. Do not expose the `private` schema merely to make PostgREST access convenient.

## Safety boundary

This review does not establish live Supabase configuration or multi-tenant readiness. Existing ticket/log paths remain unscoped as documented in the other audits. Preserve the current anon INSERT-only ticket permissions; do not add public reads or updates. Production SQL, RLS/policy changes, secrets, and deployment require separate explicit approval.

## Project dashboard observation (user-shared, 2026-12-29)

The project administrator shared the Data API Settings screen for the target project. The visible configuration was reported as:

- **2 of 3 schemas exposed**: `public` and `graphql_public` checked; `private` unchecked.
- **0 of 6 tables exposed**.
- **0 of 8 functions exposed**.
- **Automatically expose new tables** appeared disabled/off.

This is a transcription of the user-shared dashboard view, not an independent API/database inspection. It records the visible Data API exposure settings only; it does **not** prove effective database grants, default privileges, RLS behavior, or the existence/accessibility of a server-only RPC. The `private` schema must remain unexposed. Do not change these settings or press Save as part of this preflight.

## Lookup transport finding

The draft grants `service_role` SELECT on `private.company_oidc_memberships`, but the user-shared Data API settings show that the `private` schema is not exposed and that zero functions are exposed. Therefore, the draft's grants alone do not establish a usable PostgREST lookup path. A server-side Supabase REST client cannot assume it can query a table in an unexposed schema, and no RPC endpoint is currently evidenced by the shared settings.

A safe next design decision must choose and review one server-only transport, for example:
- a narrowly scoped server-side database connection that can query the unexposed private table; or
- a carefully reviewed server-only RPC in an already-approved exposed schema, with fixed `search_path`, strict input validation, minimal returned fields, and EXECUTE restricted to the intended server role.

Do not expose the `private` schema, enable broad table/function exposure, or add client-role grants as a shortcut. Do not create or execute an RPC migration until the project administrator explicitly approves the design and staging review. The current repository does not prove which transport is configured or available.

## Updated decision

The dashboard observation supports keeping the membership table in the unexposed `private` schema, but it does not establish a safe lookup mechanism. Continue to block SQL execution and adapter wiring until effective grants/default privileges and a reviewed server-only access route are verified by an authorized administrator. Prefer a narrowly granted server-only mechanism; do not expose `private` or enable broad table exposure to make the lookup work.


## Live project metadata inspection — 2026-12-30

The project administrator subsequently ran SELECT-only metadata queries in the target Supabase project and shared redacted results. See `docs/security/supabase-live-membership-metadata-observations-2026-12-30.md` for the detailed evidence.

Key findings:
- `company_members` has UUID columns `id`, `company_id`, and `user_id`, plus text `role` and timestamptz `created_at`.
- A foreign key was observed for `company_id`; no foreign key was returned for `user_id`.
- Four policies were observed. Critically, `members_insert` is assigned to `authenticated` and both its `qual` and `with_check` are NULL. The privilege query also reported table-level INSERT for `authenticated`. This is a high-priority membership-escalation risk if RLS is active; if RLS is not active, the policy catalog provides no protection either. Do not onboard tenants or wire membership resolution until effective RLS state and a restrictive provisioning design are reviewed.
- The two private helper functions are SECURITY DEFINER with empty search paths; EXECUTE was observed for `authenticated` and `postgres`, with no PUBLIC grant row.
- `anon` had no table privileges in the query output. `service_role` also unexpectedly showed no table privileges; reconcile this before selecting a server-only lookup transport.
- No triggers were returned for `company_members`. The constraints query returned five rows, but the shared output did not show their definitions.
- These SELECT-only inspections did not change production data, schema, grants, policies, or secrets.

**Updated decision:** The live membership metadata introduces an additional no-go condition: do not activate tenant membership until the INSERT policy and effective RLS/grants have been independently reviewed and corrected through a separately approved change. Do not use broad grants, expose `private`, or infer identity from email as a workaround.
