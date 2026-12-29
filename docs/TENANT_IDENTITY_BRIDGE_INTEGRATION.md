# Streamlit OIDC tenant bridge — integration contract

## Status

Two fail-closed entry points now exist in `tenant_identity_bridge.py`:

- `resolve_streamlit_tenant()` preserves the current restricted owner flow and requires the deployment-wide approved-email allowlist.
- `resolve_streamlit_member_tenant()` is a separate employee-membership flow. It requires a logged-in Streamlit OIDC identity, exact configured issuer, non-empty exact subject, verified email, and a trusted server-side issuer+subject membership lookup. It does not require the employee email to be in the global owner allowlist.

Both require a server-only lookup adapter. Neither entry point is wired into `app.py`; no database lookup adapter exists yet, and no production database change has been made. These are tested code seams, not a live tenant integration.

## Required lookup contract

The future adapter must:

1. Run only on the server using a server-side credential that is never sent to the browser.
2. Accept the exact validated OIDC `issuer` and `subject` strings.
3. Return membership rows containing `issuer`, `subject`, `company_id`, `role`, and boolean `enabled`.
4. Return all matching rows (including duplicates) so the resolver can reject zero or multiple matches.
5. Fail closed on network errors, permission errors, malformed responses, and timeouts.
6. Never accept a company ID, role, issuer, or subject supplied by a form, query parameter, URL, or editable session state.

The resolver requires exactly one enabled membership, a valid UUID company ID, and one of the currently supported roles: `owner`, `admin`, or `agent`.

## Authentication integration remains a separate gate

The existing `require_nexora_access()` gate in `nexora_auth.py` still requires every signed-in email to appear in the deployment-wide `nexora_auth.allowed_emails` list. The new member resolver does not remove or bypass that app-level gate because it is not wired into `app.py`.

That is suitable for the current restricted single-owner deployment, but it is not a complete employee-onboarding model for many customer companies. Do not simply remove the current allowlist check from the live app.

Before multi-company activation, implement and test a separate app authentication path that:
- Continues to require a validated, logged-in OIDC identity, an exact configured issuer, a stable non-empty subject, and a verified email.
- Uses the server-side issuer + subject membership lookup as the authorization decision for ordinary company users.
- Keeps any platform-owner or emergency-operator allowlist separate from ordinary company membership.
- Does not authorize by email domain, company name, user-editable session values, or a client-supplied company ID.
- Preserves the existing single-owner sign-in behavior until the replacement path has passed staging and regression tests.

## Required configuration and database verification

Before implementing the adapter, an authorized project operator must verify—without exposing secrets:

- The actual primary key and data type of `public.companies.id`.
- The actual definitions, foreign keys, unique constraints, and RLS policies for `public.company_members`.
- Whether the proposed private membership mapping table exists and its effective grants/default privileges.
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
- Missing, duplicate, disabled, malformed, and unavailable memberships must deny access.
- Tests proving an authorized employee can resolve tenant membership without being added to a global owner allowlist, while an identity with no membership is denied.
- Existing login, ticket, alert, webhook, and security regression tests must remain green.

Staging verification and operational/load checks must also be completed.

## Safety boundary

This document does not authorize production SQL, Supabase policy/grant changes, secret changes, deployment, PR merge, or a multi-tenant-readiness claim. Keep PR #20 Draft until all release gates are evidenced.
