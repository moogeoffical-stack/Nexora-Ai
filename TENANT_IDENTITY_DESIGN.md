# Nexora AI — tenant identity design decision

Date: 2026-12-30
Status: design only; no production code or database changes.

## Verified repository facts

- The repository uses Streamlit's built-in `st.login()` / `st.user` authentication interface in `nexora_auth.py`.
- The current gate checks the logged-in state, exact configured issuer when `expected_issuer` is set, verified email, opaque non-empty `sub`, and an explicit email allowlist.
- `tenant_identity_bridge.py` expects `iss`, `sub`, `email`, and `email_verified` from the authenticated user object and fails closed if they are missing.
- `requirements.txt` installs `streamlit[auth]` without a version pin. No repository `runtime.txt` was found during this review; the exact deployed Streamlit version is therefore not established by repository evidence.
- The bridge and tenant resolver are not wired into `app.py`; there is no trusted server-only membership lookup adapter in the application flow.
- The current Supabase `company_members.user_id` points to a Supabase Auth user. The reviewed owner row is not evidence that the Google OIDC `sub` is linked to that Supabase Auth user.
- Therefore, the Google `sub` must not be treated as `auth.uid()`, and email equality alone must not authorize a tenant.
- The current app has server-side Supabase secret-key access. Such access bypasses RLS and therefore requires strict trusted server-side authorization on every operation.

## Official Streamlit documentation findings

The current Streamlit documentation describes `st.user` as a read-only, dict-like object populated from the OIDC identity token when authentication is configured. Its Google example includes `iss`, `sub`, `email`, and `email_verified`, matching the claims expected by Nexora's bridge. This establishes API capability, not proof that the deployed Nexora instance currently exposes those claims.

Streamlit also documents that identity tokens contain issuance (`iat`) and expiration (`exp`) times, but Streamlit does not implicitly check those times for application-specific expiry behavior. Before production activation, Nexora must explicitly review token-time handling and session expiry/logout behavior. Do not print or log the full `st.user` object or its tokens during verification.

References:
- https://docs.streamlit.io/develop/api-reference/user/st.user
- https://docs.streamlit.io/develop/concepts/connections/authentication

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
6. Do not log OIDC tokens, secrets, full identity objects, or unnecessary personal data.
7. Explicitly review `iat` / `exp` handling and session expiry before production activation.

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
- A malformed or expired identity/session is denied according to the reviewed expiry policy.
- A can read/insert/update only A's records.
- B can read/insert/update only B's records.
- A cannot read or update B's ticket even when the ticket ID is known.
- No anonymous caller can read or update tickets, logs, memberships, or company records.
- A user cannot self-enroll, change their company ID, or promote their role.
- Existing Nexora login, ticket creation, alerts, webhook, and security checks continue to work without weakening current safeguards.

## Current release decision

NOT READY for multi-company production. This document is a design proposal only. No migration has been applied, no RLS policy has been changed, no secrets have been read or changed, and no production records have been modified.
