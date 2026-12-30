# Server-only membership lookup architecture proposal

Date: 2026-12-30
Status: design proposal only. No SQL, migration, production change, or app integration is included.

## Decision summary

Prefer a narrowly scoped, server-only PostgREST RPC façade in the exposed `public` schema, backed by identity-link and membership tables kept outside client access (for example, in the unexposed `private` schema), **only if staging proves every condition below**.

The RPC must execute with a tightly controlled definer role, use a fixed empty search path and fully qualified object names, return only the minimum membership fields, and be executable only by the intended server role. It must not grant that role direct table access. The exact function owner, role grants, API exposure, and definer behavior must be verified in staging before implementation.

This is a candidate, not an approved production design. If staging cannot prove this boundary, stop and evaluate a direct server-side database connection with a dedicated least-privilege role as a separate alternative. Do not fall back to broad service-role table grants, exposing `private`, or client-side lookup.

## Why this candidate fits the observed constraints

Known observations from the production metadata review:
- The `private` schema is not exposed through the Supabase Data API and should remain unexposed.
- The reported `service_role` table privileges on `public.company_members` were false for SELECT/INSERT/UPDATE/DELETE; effective grants still need reconciliation.
- The existing `authenticated` `members_insert` policy had no visible `WITH CHECK`, which blocks any membership onboarding flow until a restrictive database-enforced provisioning path is designed and verified.
- The OIDC resolver primitives accept a trusted issuer + subject mapping and do not treat email as tenant identity.
- There is no verified production membership lookup adapter connected to `app.py`.

A narrowly scoped RPC can avoid granting direct table reads to the server API role, but only if the definer function is correctly owned and secured. A function in `private` may not be callable through the current API exposure configuration; exposing that schema is not the proposed workaround. The public RPC is only a minimal façade, not a public data surface.

## Proposed request and response contract

Server-side caller supplies:
- verified OIDC issuer (exact allowlisted issuer string);
- verified OIDC subject (stable non-empty `sub`);
- optionally a selected company UUID when the identity has multiple active memberships.

The server must obtain issuer and subject only from already verified authentication claims. Never accept raw browser-provided identity claims as trusted inputs.

RPC returns zero or more minimal active membership records:
- `company_id` (UUID);
- `membership_id` (UUID, if required by downstream authorization);
- `role` (allowlisted role enum/text).

Do not return email, full user profile, secrets, raw tokens, internal notes, or unrelated company data.

The application then applies these rules:
1. Zero rows: deny tenant access.
2. One active row: select that company.
3. Multiple rows: require a selected company that exactly matches one returned active membership.
4. Duplicate or contradictory rows: deny and emit a redacted security event.
5. RPC error, timeout, malformed payload, unknown role, or unavailable identity mapping: deny; never use cached or client-supplied company context as a fallback.

The RPC must not create, update, delete, or provision membership rows. Lookup and provisioning are separate security capabilities.

## Database-side security requirements

In a disposable staging project, prove all of the following before implementing the RPC:

- The identity-link relation is not readable or writable by `anon` or `authenticated`; it is not exposed through PostgREST.
- Identity mapping is exact on both issuer and subject and resolves to a real Supabase Auth user UUID through an independently verified administrative process.
- Identity mapping has a uniqueness rule for the issuer + subject pair and rejects ambiguous active links.
- The membership query returns only active memberships for the mapped Auth UUID.
- The function has a fixed empty `search_path`; all referenced relations/functions are schema-qualified.
- The function owner is a controlled database role with only the rights needed for the function's query. Do not assume a default owner or rely on an unreviewed `postgres` ownership pattern.
- Execute privilege is explicitly revoked from `PUBLIC`, `anon`, and `authenticated`, and granted only to the intended server API role.
- No direct SELECT privilege on identity-link or membership tables is granted to the server API role unless separately justified and reviewed.
- The public RPC exposes no dynamic SQL, arbitrary table name, caller-selected user UUID, role mutation, or arbitrary company lookup.
- Function behavior is verified under the actual PostgREST role/JWT used by the server adapter, not merely by running the function as a database owner in SQL editor.
- API schema exposure and PostgREST schema cache behavior are verified without exposing the `private` schema.
- Errors are generic to the caller; internal diagnostics are redacted and never include credentials or raw OIDC tokens.

## Provisioning must remain separate

Do not use the lookup RPC to add memberships.

A separate staging-only provisioning design must establish:
- who is allowed to invite/add a member to a company;
- how the caller's owner/admin authority is verified against the target company;
- which roles may be granted and which roles are forbidden through self-service;
- how duplicate, disabled, revoked, and cross-tenant memberships are handled;
- how membership changes are audited;
- how database constraints and RLS/policies prevent privilege escalation even if the UI is bypassed.

The current permissive INSERT policy with missing `WITH CHECK` is a blocker. Do not enable tenant onboarding until a database-enforced provisioning mechanism has passed negative tests.

## Staging acceptance tests

In addition to `supabase-membership-staging-verification-plan.md`, require:

1. `anon` cannot execute the RPC.
2. `authenticated` cannot execute the RPC.
3. The intended server role can execute the RPC but cannot directly SELECT the underlying membership or identity-link tables.
4. A valid issuer + subject returns only that Auth user's active memberships.
5. Same subject with another issuer returns no memberships.
6. A changed subject returns no memberships.
7. A caller cannot supply another user's Auth UUID to enumerate memberships.
8. A selected company not in the returned active membership set is rejected by the application.
9. Duplicate mapping, duplicate membership, disabled mapping, revoked membership, unknown role, timeout, and database error all fail closed.
10. Two concurrent sessions for different tenants cannot share membership results or session cache entries.
11. Function privileges are tested using the actual server API key/role mode selected for the adapter.
12. All tests run with synthetic identities and synthetic companies in staging.

## Alternative: dedicated direct database connection

Consider only if a narrowly scoped PostgREST RPC cannot be safely exposed:
- use a dedicated database role, not a superuser and not a broad owner role;
- grant only SELECT on the exact required columns/relations or a restricted view;
- keep credentials server-side and use a separate secret for staging;
- prove connection pooling, TLS, network restrictions, role inheritance, and least privilege;
- keep identity-link data inaccessible to client roles;
- use explicit transaction/read-only behavior where possible.

Do not assume the current Supabase `service_role` is equivalent to a dedicated least-privilege database role. Reconcile effective privileges first.

## Explicit no-go conditions

Do not implement, connect, or claim tenant isolation if:
- effective grants or function owner cannot be established;
- the RPC is executable by client roles;
- the server role can read more tenant data than required;
- the identity mapping is email-based or ambiguous;
- the function accepts arbitrary user/company IDs;
- provisioning remains open to self-escalation;
- the real PostgREST request path has not been tested;
- any cross-tenant negative test succeeds.

## Scope and status

This document is a design proposal only. It adds no SQL or code and makes no production configuration changes. It does not establish that the production project currently supports this pattern. PR #20 remains Draft and must not be merged as part of this work.