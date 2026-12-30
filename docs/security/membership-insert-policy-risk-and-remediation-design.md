# Membership INSERT policy risk and remediation design

Date: 2026-12-30
Status: branch-only security design; **not SQL and not approved for production execution**.

## Evidence from the target Supabase project

The project administrator shared redacted results from SELECT-only metadata queries:

- `public.company_members` has an RLS policy named `members_insert` for `authenticated`.
- The policy catalog returned `qual = NULL` and `with_check = NULL` for that policy.
- The role privilege query returned table-level INSERT, UPDATE, DELETE, and SELECT privileges for `authenticated`.
- No trigger was returned for `public.company_members`.
- Effective RLS enablement/force flags, inherited grants, column grants, default privileges, and the exact constraints were not established by the shared results.

PostgreSQL INSERT policies use `WITH CHECK`; when omitted, the policy does not constrain the inserted row. If RLS is enabled, the observed permissive INSERT policy therefore does not bind a new membership to an authorized company owner or provisioning operator. If RLS is disabled, the policy catalog is not protecting the table at all. This is a critical membership-escalation risk, not proof that a particular exploit has been executed.

## Immediate decision

**No-go for tenant onboarding and live membership resolution.** Do not wire `resolve_streamlit_member_tenant` into `app.py`, and do not treat the current `company_members` table as safe for self-service membership changes.

No production changes are authorized by this document. Do not run a migration, change policies/grants, expose the `private` schema, broaden API access, or alter secrets.

## Required design properties

Any future membership-provisioning design must satisfy all of the following:

1. Ordinary `authenticated` clients cannot directly create arbitrary `company_members` rows.
2. The caller cannot choose or override the target `user_id`, `company_id`, `role`, or enabled state.
3. Provisioning is available only through a separately authenticated, authorized administrative path.
4. The provisioning path validates the operator's authority over the exact existing company and enforces an explicit role allowlist and least privilege.
5. Owner creation, owner transfer, recovery, role elevation, and membership revocation require separately defined approval rules; no caller can self-assign owner.
6. Identity matching uses an independently verified Supabase Auth UUID reached through the exact OIDC issuer + subject identity link. Never infer a mapping from email equality or assume OIDC `sub` equals `auth.uid()`.
7. Every provisioning change is auditable without recording tokens, passwords, or unnecessary personal data.
8. The existing anonymous ticket INSERT-only boundary remains unchanged.

## Candidate control patterns for independent review

These are architecture options, not instructions to apply them now:

- **Server-only provisioning:** remove direct client INSERT capability and perform membership changes through a narrowly scoped server-side administrative mechanism. The server must authenticate the operator, validate company authority, and use an audited allowlist.
- **Constrained database RPC:** if a database function is chosen, it must have a fixed safe `search_path`, fully qualified object references, strict input validation, explicit authorization checks, narrowly scoped EXECUTE grants, and tests proving ordinary clients cannot call it to create or elevate memberships. A SECURITY DEFINER function without these controls is not acceptable.
- **Owner-managed membership:** if company owners may invite members, the database must prove the authenticated caller is an owner of the exact target company and must not allow owner creation, transfer, or escalation through the ordinary invite path.

Do not choose among these options until the actual Supabase role/grant configuration is reconciled. The live metadata query unexpectedly reported no table privileges for `service_role`; do not assume that role currently provides a working server-only PostgREST route.

## Verification gates before any implementation

An authorized reviewer must inspect:

- `pg_class.relrowsecurity` and `relforcerowsecurity` for `public.company_members`;
- every policy, including permissive/restrictive mode and all `USING` / `WITH CHECK` expressions;
- effective table and column privileges, inherited role memberships, default privileges, and API-exposed schemas;
- exact primary key, unique constraints, foreign keys, and check constraints;
- ownership and execution context of any proposed provisioning function;
- whether the proposed server-only route is actually available in the target project.

Use a separate staging project and synthetic users/companies to prove:

- an ordinary authenticated user cannot insert a membership for themselves or another user into any company;
- a non-owner cannot add, change, or remove memberships;
- an owner cannot create another owner or elevate their own role through the ordinary invite route;
- authorized provisioning succeeds only for the approved company and role;
- duplicate, disabled, revoked, unknown, wrong-issuer, and malformed identity mappings fail closed;
- cross-tenant attempts fail even when the caller knows another company's UUID.

## Implementation boundary

The current branch contains identity-resolution primitives and synthetic unit tests, but no trusted membership lookup or provisioning path is wired into the application. The existing app ticket/log/settings/knowledge-base/notification paths remain outside tenant isolation. This design does not establish multi-tenant readiness.
