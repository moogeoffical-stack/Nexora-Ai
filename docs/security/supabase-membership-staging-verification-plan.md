# Staging verification plan — Supabase membership lookup and provisioning

Date: 2026-12-30
Status: branch-only test plan; **not SQL, not a migration, and not approval to change production**.

## Purpose

Define the smallest safe way to prove a trusted server-only membership lookup and a non-escalatable membership-provisioning path before either is connected to the live Streamlit application.

This plan does not assume that the current Supabase project has a usable service-role PostgREST route. The user-shared metadata reported no table privileges for `service_role`, the `private` schema is not exposed through the Data API, and the `authenticated` INSERT policy on `public.company_members` had NULL `WITH CHECK`. These observations remain blockers until independently reconciled.

## Non-negotiable boundaries

- Use a separate disposable Supabase staging project, never the production project.
- Use synthetic users, synthetic companies, synthetic OIDC issuer/subject pairs, and fake support tickets only.
- Do not copy production customer rows, user UUIDs, credentials, tokens, or secrets into staging.
- Keep the `private` schema unexposed to client-facing Data API roles.
- Do not grant `anon` or `authenticated` broad access to identity-link records.
- Do not weaken the existing anonymous ticket INSERT-only boundary.
- Do not use email equality, email domain, display name, or an unverified OIDC `sub` as the Supabase Auth UUID.
- Do not execute the existing draft SQL in production. Any staging DDL must be separately reviewed and run only by an authorized administrator after the staging project is confirmed.
- Do not wire the resolver or adapters into `app.py` until all gates in this plan pass.

## Phase 1 — establish staging facts

An authorized administrator records, without sharing secrets:

1. The staging project is distinct from production.
2. The actual column types, primary/unique/check constraints, and foreign keys for the staging membership tables.
3. RLS enabled/forced state and every policy's permissive/restrictive mode, command, `USING`, and `WITH CHECK`.
4. Effective schema, table, column, and function privileges for `anon`, `authenticated`, and the intended server role, including inherited roles and default privileges.
5. Which schemas and functions are exposed through the staging Data API.
6. Whether the intended server-only transport is a direct server-side database connection or a narrowly scoped RPC. Do not presume PostgREST can access an unexposed schema.
7. How the staging operator independently verifies and provisions the OIDC issuer + subject to Supabase Auth user UUID link.

**Stop condition:** if any of these facts are unknown or contradictory, do not implement or connect a lookup adapter.

## Phase 2 — verify identity mapping

Create synthetic Supabase Auth users and test identity-link records through the approved staging-only administrative path.

Required cases:

- Exact trusted issuer + subject maps to exactly one expected Auth UUID.
- Same subject under a different issuer does not match.
- Same issuer with a different subject does not match.
- Unverified email, email-only match, display-name match, and assumed `sub == auth.users.id` all fail.
- Missing, duplicate, disabled, revoked, malformed, or unknown mapping fails closed.
- Lookup timeout, database error, malformed response, or unexpected row count returns no membership context.
- No secret, bearer token, raw OIDC token, or unnecessary personal data appears in logs.

## Phase 3 — verify membership authorization

Use at least two synthetic companies (Tenant A and Tenant B), two ordinary members, and one authorized staging owner.

Required negative and positive cases:

- Ordinary authenticated user cannot insert a membership for themselves or another user into either tenant.
- Tenant A owner cannot add, update, or delete a Tenant B membership.
- Ordinary member cannot elevate their own role or create an owner.
- Owner cannot self-assign owner through an ordinary invite path.
- Authorized provisioning succeeds only for the exact company the operator owns and only for an explicitly allowed non-owner role.
- Duplicate membership, unknown company, unknown user, invalid role, disabled identity, and revoked membership are rejected.
- Client-supplied `company_id`, `user_id`, or `role` never overrides trusted server-side authorization context.
- Revocation takes effect on the next authorization decision; stale session state is cleared before tenant data is rendered.

**Pass criterion:** every unauthorized attempt is denied by database-enforced controls, not merely hidden by the UI or filtered by client code.

## Phase 4 — verify tenant data boundaries

Using synthetic tickets and audit records only:

- Tenant A cannot read, update, or delete Tenant B tickets or logs, even when it knows Tenant B UUIDs and ticket IDs.
- Ticket status updates require both trusted `company_id` and ticket identifier.
- Inserts derive tenant ownership from trusted membership context, not display names or client payload.
- Audit-log reads and writes are tenant-scoped and do not accept a caller-selected tenant.
- Settings and knowledge-base records have explicit persistent tenant ownership before they are treated as tenant data.
- Notification destinations, Make events, retries, and Gmail routing are tenant-bound; one tenant cannot receive another tenant's event.
- Historical rows with unknown ownership remain quarantined; do not guess ownership from organization display names.

## Phase 5 — transport and operational checks

For the selected server-only lookup transport:

- Prove it works in staging using the exact intended credential mode and role.
- Confirm least-privilege access to only the required identity-link and membership fields.
- Confirm the private identity-link schema remains inaccessible to `anon` and `authenticated`.
- Confirm credentials are loaded only server-side, are never returned to the browser, and are never logged.
- Confirm network errors, timeouts, invalid credentials, and malformed responses fail closed.
- Confirm tenant-specific cache/session state is cleared on identity change, membership revocation, and company switch.
- Exercise concurrent sessions for Tenant A and Tenant B to detect state leakage.

## Evidence required for approval

Attach only redacted staging evidence:

- Schema/constraint and RLS/policy review.
- Effective privilege matrix and proof of the selected server-only transport.
- Test results for all identity, provisioning, tenant A/B isolation, revocation, failure, and concurrency cases.
- Code review of the concrete lookup adapter and its integration boundary.
- CI results for the exact PR head.
- Independent reviewer sign-off.

Never attach tokens, passwords, API keys, raw JWTs, customer records, or unredacted identity data.

## Decision gates

1. **Staging facts incomplete:** stop; keep resolver and adapter disconnected.
2. **Identity mapping not independently proven:** stop; do not resolve memberships.
3. **Membership INSERT not constrained by database-enforced authorization:** stop; no tenant onboarding.
4. **Server-only transport not proven:** stop; do not add guessed credentials or broaden schema exposure.
5. **Any tenant A/B negative test fails:** stop; do not wire app paths or claim tenant isolation.
6. **All staging gates pass:** prepare a separate implementation/review proposal. Production changes still require a separate explicit approval and rollout plan.

## Current project status

The PR contains fail-closed identity and tenant data primitives with synthetic tests, but no verified production membership lookup or provisioning path is connected. Existing live app ticket/log/settings/knowledge-base/notification paths are not yet comprehensively tenant-scoped. This plan is a staging test specification only and does not establish production readiness, certification, or 1,000-tenant capacity.
