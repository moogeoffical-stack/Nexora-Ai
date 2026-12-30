# Server-only OIDC membership lookup — design note

**Status: proposal only.** This document is not a migration and must not be run as SQL. No Supabase project settings, schemas, grants, tables, policies, or secrets were changed.

## Goal

Resolve one already-authenticated Google OIDC identity to exactly one existing Supabase Auth user, then retrieve all company memberships for that Auth user from `public.company_members`. A single membership may be selected automatically; multiple memberships require an explicit company selection that is revalidated against the trusted rows. The browser must never choose its own user ID, company, role, issuer, subject, or enabled state.

## Authoritative identity relationship

Do not treat Google OIDC `sub` as `auth.users.id` or `auth.uid()`. They are different identifiers.

The current draft design is corrected to use this chain:

1. Exact validated OIDC `issuer + subject` matches one private identity-link row.
2. That row contains `user_id`, a UUID foreign key to `auth.users(id)`.
3. The trusted lookup joins `public.company_members` on `company_members.user_id = identity_link.user_id`.
4. Company ID and role come from `company_members`, not duplicated values in the identity-link table.
5. The identity link must be enabled. Return every matching company-membership row; zero memberships deny access, while multiple memberships require an explicit company selection revalidated against the returned rows.

This preserves `company_members` as the authoritative source for company membership and role. The identity-link row is only the explicit bridge between an external OIDC identity and a Supabase Auth user.

## Provisioning the identity link

An authorized operator must establish the `user_id` relationship through trusted Supabase Auth identity records or another independently verified administrative process. Do not infer it from email equality, email domain, display name, or a Google subject copied into a UUID field. If the Google identity is not verifiably linked to the intended Supabase Auth user, do not provision the link.

The current repository and dashboard observations do not prove that such a link exists for the current owner account. No user ID or mapping is assumed.

## Preferred server-only lookup shape for review

A future adapter may use a narrowly scoped server-only database connection or a reviewed RPC if the actual Supabase project supports it safely.

- Input: only the exact `p_issuer` and `p_subject` from the validated server-side Streamlit identity.
- Read the private identity-link row using exact equality.
- Join `public.company_members` by `user_id`.
- Return all company-membership matches with only the fields needed by the resolver: `issuer`, `subject`, `company_id`, `role`, and the identity-link `enabled` value.
- Do not return email, tokens, identity metadata, or unrelated company/member data.
- Never accept `user_id`, `company_id`, `role`, `enabled`, issuer, or subject from browser/session-state input.
- The application rejects zero identity links, duplicate identity links, disabled links, malformed values, invalid roles/UUIDs, timeouts, and all lookup errors. Multiple company memberships are supported only with explicit selection.

Do not assume that the private schema is exposed through PostgREST. The user-shared dashboard view showed `private` unchecked; this is not proof of effective grants or a working server-only route. Do not expose the private schema just to make lookup work. Verify exposed schemas, effective grants, default privileges, table RLS, and the exact server-only access mechanism before selecting an adapter.

## Required schema verification before migration

An authorized project administrator must verify, without sharing secrets:

- `public.company_members.user_id` is a UUID and its actual FK/relationship to `auth.users(id)`.
- Exact `company_members.company_id` and `role` definitions, constraints, and membership semantics.
- The actual `companies` primary key and relationship, if needed by the reviewed schema.
- Whether one Auth user can have multiple company membership rows; the approved design supports multiple rows, with explicit company selection and role derived independently from each row.
- The private schema, effective grants/default privileges, RLS, and server-only lookup route.
- The verified OIDC issuer and subject are obtained from the authenticated server-side identity; never log the full identity object or tokens.

The SQL under `supabase/drafts/` is review material only. Do not execute it as part of this code change.

## Application-side fail-closed rules

1. Validate the OIDC identity and token-time claims using the supported Streamlit authentication runtime.
2. Require exact configured issuer equality and an exact non-empty subject.
3. Require exactly one enabled identity link; retrieve all corresponding company memberships and require explicit selection when more than one exists.
4. Take `company_id` and `role` only from `company_members`.
5. Treat missing, disabled, duplicate, ambiguous, malformed, revoked, timed-out, or failed lookup as access denied.
6. Construct the sealed tenant context only after all checks pass.
7. Do not fall back to the old global company/session-state selection if tenant resolution fails.

## Required review and tests before app wiring

- Inspect actual Supabase exposed schemas, grants, default privileges, table RLS, and service-role usage.
- Confirm client roles cannot read identity links or execute the server-only lookup.
- Confirm exact issuer + subject matching and verified mapping to the expected Auth UUID.
- Test unknown, disabled, duplicate, ambiguous, malformed, revoked, and database-error cases.
- Confirm an identity for company A cannot resolve or read company B.
- Add owner-controlled provisioning, disable/revoke, transfer, recovery, and audit controls; no self-enrollment.
- Only after separate approval, design tenant filters for every ticket, log, settings, KB, export, alert, webhook, cache, and background-job path.

## Explicit non-goals

This lookup alone does **not** provide multi-tenant isolation. Existing ticket and log records do not yet have trusted company ownership, and existing read/update paths still require tenant scoping. Do not onboard multiple companies or claim multi-tenant readiness until those paths and their integration tests are complete.
