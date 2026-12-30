# Tenant Isolation Rollout Gates

Date: 2026-12-29
Status: planning only; no production changes authorized or performed.

## Gate 1 — Trusted identity and membership

- Verify the Google OIDC token server-side: signature, issuer, audience, expiry, and subject.
- Do not assume Google OIDC `sub` equals Supabase `auth.uid()`.
- Select one documented identity bridge. Do not use email equality as authorization.
- Resolve exactly one enabled membership from a server-only source.
- Membership provisioning must be owner-controlled; no self-enrollment.
- Missing, duplicate, disabled, malformed, timed-out, or unavailable membership lookup must deny access.

**Exit evidence:** reviewed identity-bridge design, trusted lookup implementation, and fail-closed tests.

## Gate 2 — Database ownership model

- Review a migration adding tenant ownership to tickets and audit logs.
- Decide how existing records are independently assigned or quarantined. Never infer ownership from editable organization-name text.
- Add appropriate foreign keys, indexes, and uniqueness constraints.
- Review RLS and grants separately. Preserve current anon INSERT-only ticket access unless a separately approved architecture replaces it.
- Never expose private membership tables or service-role credentials to browsers.

**Exit evidence:** migration reviewed, staging validation completed, and rollback plan documented. No production SQL until explicit approval.

## Gate 3 — Application integration

Integrate only after Gates 1 and 2 are approved:
- Ticket create: trusted company ID added server-side.
- Ticket list/read: every query includes trusted company ID.
- Ticket delivery update: both record ID and trusted company ID required.
- Audit-log write/read: same tenant scope.
- Settings and knowledge bases: persisted and queried by trusted company ID.
- Email/webhook routing, retries, exports, caches, and background jobs: tenant-scoped.
- Remove authorization reliance on `st.session_state.company_name`.

**Exit evidence:** code review confirms every data path uses a resolver-issued TenantContext.

## Gate 4 — Isolation and regression tests

Use synthetic data only:
- Company A and Company B have distinct company IDs.
- Test shared record IDs across tenants.
- A cannot read, update, export, or trigger notifications for B.
- Missing identity and caller-supplied tenant IDs are denied.
- Anonymous read/update remains denied; existing INSERT-only policy remains intact.
- Disabled/duplicate memberships and role escalation are denied.
- Existing ticket, Gmail, webhook, multilingual, and security regression behavior remains intact.

**Exit evidence:** deterministic tests pass plus staging end-to-end tests with two separately provisioned tenants.

## Gate 5 — Controlled rollout

- Start with a small, explicitly provisioned pilot.
- Monitor authorization denials and unexpected cross-tenant access signals without logging secrets or sensitive customer content.
- Validate concurrency, rate limits, backup/restore, and operational support before scaling.
- Treat 1,000+ tenants as a capacity target requiring load testing, not a current capability claim.

## Current stop conditions

Do not activate multi-tenant onboarding while any of these remain true:
- Trusted identity bridge is unverified.
- Membership lookup is not implemented and reviewed.
- Ticket/log rows lack verified tenant ownership.
- Any server-key read/update path lacks a mandatory company filter.
- Notifications or background jobs can cross tenant boundaries.
