# Streamlit OIDC tenant bridge — integration contract

## Status

Two fail-closed entry points now exist in `tenant_identity_bridge.py`:

- `resolve_streamlit_tenant()` preserves the current restricted owner flow and requires the deployment-wide approved-email allowlist.
- `resolve_streamlit_member_tenant()` is a separate employee-membership flow. It requires a logged-in Streamlit OIDC identity, exact configured issuer, non-empty exact subject, verified email, and a trusted server-side issuer+subject membership lookup. It does not require the employee email to be in the global owner allowlist.

Both require a server-only lookup adapter. Neither entry point is wired into `app.py`; no database lookup adapter exists yet, and no production database change has been made. These are tested code seams, not a live tenant integration.

## Identity mapping contract

Google OIDC `sub` is not a Supabase Auth UUID. Never compare them as if they were the same value and never use email equality alone to authorize membership.

The proposed identity-link table maps exact OIDC `issuer + subject` to `auth.users.id` (`user_id`). The trusted server-side lookup then joins `public.company_members` on `company_members.user_id = identity_link.user_id`. The company ID and role must come from `company_members`; do not duplicate those authorization fields in the identity-link table.

An authorized operator must verify the identity-to-Auth-user relationship from trusted Supabase Auth identity data or an independently verified administrative process before provisioning. No mapping is currently assumed or proven for the Nexora owner account.

## Required lookup contract

The future adapter must:

1. Run only on the server using a server-side credential that is never sent to the browser.
2. Accept the exact validated OIDC `issuer` and `subject` strings.
3. Match one enabled private identity-link row and join `public.company_members` using its `user_id`.
4. Return all matching membership rows, including duplicates, with `issuer`, `subject`, `company_id`, `role`, and boolean `enabled`.
5. Return all rows needed to detect ambiguous memberships; never silently select the first row.
6. Fail closed on network errors, permission errors, malformed responses, missing links, disabled links, zero memberships, duplicate identity links, malformed membership rows, and timeouts. Multiple distinct company memberships are supported with explicit selection.
7. Never accept a user ID, company ID, role, issuer, subject, or enabled state supplied by a form, query parameter, URL, or editable session state.

The identity link must be unique and enabled. The resolver supports multiple company memberships, but requires an explicit selected company when more than one exists; the selected company must match exactly one returned row with a valid UUID and role (`owner`, `admin`, or `agent`).

## Authentication integration remains a separate gate

The existing `require_nexora_access()` gate in `nexora_auth.py` still requires every signed-in email to appear in the deployment-wide `nexora_auth.allowed_emails` list. The new member resolver does not remove or bypass that app-level gate because it is not wired into `app.py`.

That is suitable for the current restricted single-owner deployment, but it is not a complete employee-onboarding model for many customer companies. Do not simply remove the current allowlist check from the live app.

Before multi-company activation, implement and test a separate app authentication path that:
- Continues to require a validated, logged-in OIDC identity, an exact configured issuer, a stable non-empty subject, and a verified email.
- Uses the server-side OIDC-to-Auth-user link plus `company_members` lookup as the authorization decision for ordinary company users.
- Keeps any platform-owner or emergency-operator allowlist separate from ordinary company membership.
- Does not authorize by email domain, company name, user-editable session values, or a client-supplied company ID.
- Preserves the existing single-owner sign-in behavior until the replacement path has passed staging and regression tests.

## Required configuration and database verification

Before implementing the adapter, an authorized project operator must verify—without exposing secrets:

- The actual primary key and data type of `public.companies.id`.
- The actual definitions, foreign keys, unique constraints, and RLS policies for `public.company_members`, especially `user_id`, `company_id`, and `role`.
- The actual relationship between `company_members.user_id` and `auth.users.id`.
- Whether the Google identity is linked to that Supabase Auth user, based on trusted Auth identity data; do not infer this from email equality.
- Whether the proposed private identity-link table exists and its effective grants/default privileges.
- A server-only lookup route that does not require exposing the `private` schema to anon/authenticated clients. Do not assume a public RPC exists.
- The exact configured Google OIDC issuer observed in the authenticated server-side session.

The draft SQL under `supabase/drafts/` is review material only. Do not execute it as part of this code change.

## Application wiring is a separate gate

Even after lookup works, do not enable tenant mode until all app paths are changed together:

- Ticket insert includes the resolver-issued `company_id`.
- Ticket list and status update filter by that same trusted `company_id`.
- Audit-log insert and read filter by the trusted `company_id`.
- Institution settings and knowledge-base records are tenant-owned.
- Gmail and webhook destinations are selected from tenant-owned server-side configuration.
- No authorization decision uses `company_name`, organization labels, email domain, or session-editable values.

Service-role requests bypass RLS, so every server-side read and update must have a tenant filter and must fail closed if context is absent.

## Tests required before activation

- Unit tests for both identity bridge entry points and the lookup adapter.
- Two-tenant database integration tests using synthetic records.
- Cross-tenant read and update attempts using known record IDs must be denied.
- Missing, duplicate, disabled, malformed, ambiguous, and unavailable memberships must deny access.
- Tests proving an authorized employee can resolve tenant membership without being added to a global owner allowlist, while an identity with no membership is denied.
- Existing login, ticket, alert, webhook, and security regression tests must remain green.

Staging verification and operational/load checks must also be completed.

## Safety boundary

This document does not authorize production SQL, Supabase policy/grant changes, secret changes, deployment, PR merge, or a multi-tenant-readiness claim. Keep PR #20 Draft until all release gates are evidenced.
