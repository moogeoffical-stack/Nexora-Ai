# Nexora AI — tenant identity design decision

Date: 2026-12-30
Status: approved architecture direction; implementation remains review-only and NOT production-ready.

## Approved product direction: one identity, multiple companies

Nexora AI is intended to be a multi-tenant SaaS platform that many independent companies can use. One verified Google OIDC identity may be a member of more than one company. After login, the user selects an organization from the companies returned by the trusted membership lookup. The selection is only a selector: the server must independently verify that the exact issuer+subject has an enabled membership for that company and derive the role from that membership.

- A company selector must list only companies the authenticated identity is actively authorized to access.
- If the identity has exactly one active membership, the app may select it automatically.
- If it has more than one, require an explicit selection; never guess.
- A submitted company ID is untrusted input until matched against the server-side membership result.
- Every request/run must build a fresh trusted TenantContext for the selected company. Switching company must replace the context and scope every subsequent data operation.
- Roles are company-specific. The same person may be an owner in one company and an agent in another.
- No company membership means deny access. Disabled or duplicate membership for the selected company means deny access.
- No self-enrollment, company creation, invitation acceptance, or role promotion is allowed without a separately reviewed owner-controlled workflow.

## Verified repository facts

- The repository uses Streamlit's built-in `st.login()` / `st.user` authentication interface in `nexora_auth.py`.
- The current gate checks logged-in state, exact configured issuer when `expected_issuer` is set, verified email, opaque non-empty `sub`, and an explicit email allowlist.
- `tenant_identity_bridge.py` expects `iss`, `sub`, `email`, and `email_verified` and validates token time claims.
- The bridge and tenant resolver are not wired into `app.py`; there is no trusted server-only membership lookup adapter in the application flow.
- The current Supabase `company_members.user_id` points to a Supabase Auth user. The reviewed owner row is not evidence that the Google OIDC `sub` is linked to that Supabase Auth user.
- Therefore, Google `sub` must not be treated as `auth.uid()`, and email equality alone must not authorize a tenant.
- The app has server-side Supabase secret-key access. Such access bypasses RLS and therefore requires strict trusted server-side authorization on every operation.

## Official Streamlit documentation findings

The current Streamlit documentation describes `st.user` as a read-only, dict-like object populated from the OIDC identity token when authentication is configured. Its Google example includes `iss`, `sub`, `email`, and `email_verified`. This establishes API capability, not proof that the deployed Nexora instance currently exposes those claims.

Streamlit documents `iat` and `exp` token claims, but application-specific expiry behavior and session expiry/logout still require explicit review. Do not print or log the full `st.user` object or tokens.

References:
- https://docs.streamlit.io/develop/api-reference/user/st.user
- https://docs.streamlit.io/develop/concepts/connections/authentication

## Proposed private membership mapping (requires separate owner approval before migration)

Use a private server-only mapping table, provisionally `private.company_oidc_memberships`, with:

- `issuer` (exact validated OIDC issuer)
- `subject` (exact verified OIDC `sub`)
- `user_id` (UUID FK to `auth.users(id)`), linked only through an independently verified administrative process
- `enabled` boolean and timestamps
- unique constraint on (`issuer`, `subject`) because this table links one external identity to one Supabase Auth user; it is not the company-membership table

One identity may belong to multiple companies through multiple authoritative rows in `public.company_members` for the linked `user_id`. The server-side lookup must return the complete set of company memberships for the exact issuer+subject, taking `company_id` and `role` only from `company_members`. The resolver requires an explicit company selection when multiple memberships are returned and accepts it only when exactly one enabled membership row matches. Never trust a client-provided role or company label.

Security requirements:

1. Enable RLS and grant no access to `anon` or `authenticated`; do not expose this table through the public API.
2. Resolve mappings only on the server after the existing Google OIDC gate succeeds.
3. Fail closed for missing, disabled, duplicate, malformed, or unknown selected memberships and lookup failures.
4. Never derive `company_id` or `role` from a form field, display name, email domain, or query parameter.
5. Do not let users self-enroll or promote themselves. Provisioning/invitations must be owner-controlled.
6. Do not log OIDC tokens, secrets, full identity objects, or unnecessary personal data.
7. Review `iat` / `exp` handling and session expiry before production activation.
8. Company-switch actions must rebuild the immutable context and must not reuse a previous tenant's cached data, UI state, or authorization result.

## Application rollout constraints

- Identity mapping alone does not provide tenant isolation. Ticket/log schema, all reads, inserts, updates, exports, settings, KB, and integrations must also be tenant-scoped.
- Keep `company_id` nullable during a staged migration. Preserve legacy records; backfill only after ownership is verified from trusted provenance.
- Do not change current RLS policies until matching app paths and policies have been reviewed together.
- The current service-role path bypasses RLS. Before release, either replace it with a user-JWT/RLS boundary or centralize all service-role operations behind tested server-side authorization and mandatory tenant filters.
- Keep anonymous ticket creation narrow; never add anonymous reads or updates.
- Organization settings, knowledge-base documents, and notification destinations must become tenant-owned persisted records before external organizations are onboarded.
- Gmail and webhook destinations must be configured per tenant and secrets kept server-side; do not reuse one company's destination for another.

## Required tests before any production rollout

Use at least two synthetic companies and two synthetic OIDC identities. Include one identity that belongs to both companies with different roles.

- Unknown identity is denied.
- Disabled membership is denied.
- A user with one membership can access only that company.
- A user with multiple memberships must select a company; each selection is rechecked against trusted membership rows.
- A company ID not in the identity's membership set is denied, even if submitted directly.
- Role is resolved separately for each company.
- Switching from A to B cannot retain A's records, cached results, or authorization context.
- A can read/insert/update only A's records; B can read/insert/update only B's records.
- A cannot read or update B's ticket even when the ticket ID is known.
- No anonymous caller can read or update tickets, logs, memberships, or company records.
- A user cannot self-enroll, change their company ID, or promote their role.
- Existing Nexora login, ticket creation, alerts, webhook, and security safeguards continue to work.

## Current release decision

NOT READY for multi-company production. The multiple-company direction is approved as a design choice, but the production implementation is not complete. Current helper changes are not wired into `app.py`, and no trusted database adapter exists. No migration has been applied, no RLS policy has been changed, no secrets have been read or changed, and no production records have been modified.
