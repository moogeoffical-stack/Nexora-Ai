# Nexora AI — tenant identity design decision

Date: 2026-12-28
Status: design only; no production code or database changes.

## Verified facts

- Streamlit Google OIDC exposes a verified identity after the existing fail-closed access gate, including a stable `sub`, verified email, and logged-in state.
- The current Supabase `company_members.user_id` points to a Supabase Auth user. The reviewed owner row is not evidence that the Google OIDC `sub` is linked to that Supabase Auth user.
- Therefore, the Google `sub` must not be treated as `auth.uid()`, and email equality alone must not authorize a tenant.
- The current app has server-side Supabase secret-key access. Such access bypasses RLS and therefore requires strict trusted server-side authorization on every operation.

## Proposed identity bridge (requires owner review before migration)

Use a private mapping table, provisionally named `private.company_oidc_memberships`, with:

- `issuer` (Google issuer, exact validated value)
- `subject` (verified OIDC `sub`)
- `company_id` (FK to `public.companies.id`)
- `role` constrained to `owner`, `admin`, or `agent`
- `enabled` boolean and timestamps
- unique constraint on (`issuer`, `subject`)

Security requirements:

1. Enable RLS and grant no access to `anon` or `authenticated`; do not expose this table through the public API.
2. Resolve the mapping only on the server after the existing Google OIDC gate succeeds.
3. Fail closed for missing, disabled, duplicate, or unknown mappings.
4. Never derive `company_id` or `role` from a form field, display name, email domain, or query parameter.
5. Do not let users self-enroll or promote themselves. An owner/admin invitation flow must be designed separately.
6. Do not log OIDC tokens, secrets, or unnecessary personal data.

## Application rollout constraints

- The bridge alone does not provide tenant isolation. Ticket/log schema, all reads, inserts, updates, exports, and integrations must also be tenant-scoped.
- Keep `company_id` nullable during a staged migration. Preserve legacy records; backfill only after ownership is verified from trusted provenance.
- Do not turn on `companies` RLS or change current ticket/log policies until matching app paths and policies have been reviewed together.
- The current service-role path bypasses RLS. Before release, either replace it with a user-JWT/RLS boundary or centralize all service-role operations behind tested server-side authorization and mandatory tenant filters.
- Keep anonymous ticket creation narrow; never add anonymous reads or updates.
- Organization name and knowledge-base settings must become tenant-owned records before external organizations are onboarded.

## Required tests before any production rollout

Use two synthetic companies and two synthetic Google identities:

- Unknown identity is denied.
- Disabled membership is denied.
- A can read/insert/update only A's records.
- B can read/insert/update only B's records.
- A cannot read or update B's ticket even when the ticket ID is known.
- No anonymous caller can read or update tickets, logs, memberships, or company records.
- A user cannot self-enroll, change their company ID, or promote their role.
- Existing Nexora login, ticket creation, alerts, webhook, and security checks continue to work.

## Current release decision

NOT READY for multi-company production. This document is a design proposal only. No migration has been applied, no RLS policy has been changed, no secrets have been read or changed, and no production records have been modified.
