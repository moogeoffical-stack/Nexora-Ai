# Tenant Session Boundary Integration Contract

**Date:** 2026-12-30  
**Branch:** `security/tenant-isolation-implementation`  
**Status:** design contract only; not wired into `app.py`.

## Purpose

Define the safe integration order for the isolated cleanup primitive in `tenant_session_state.py`. The cleanup helper is not an authentication mechanism and does not establish tenant ownership.

## Non-negotiable ordering

1. Read identity only from the authenticated server-side OIDC session. Do not accept issuer, subject, role, or company ID from editable UI fields, query parameters, form payloads, or organization display values.
2. Validate the OIDC session using the existing identity bridge: authenticated session, exact configured issuer, exact non-empty subject, verified email where required, and valid token time claims.
3. Perform a fresh server-only membership lookup for the exact issuer + subject. Do not use cached membership as authorization. The lookup must follow the separately reviewed identity-link → verified Supabase Auth user ID → `company_members.user_id` relationship.
4. Resolve the selected company against the returned enabled memberships using `resolve_tenant_context_with_lookup`. A company ID supplied by the UI is only a selector; it grants no access by itself. Require explicit selection when more than one enabled membership exists.
5. If identity validation, lookup, or resolution fails, do not render or query tenant-owned records. Clear any previously loaded tenant-owned session state before returning an access-denied view. Do not preserve stale tenant data as a fallback.
6. After successful resolution, compare the newly resolved immutable context with the prior server-held context. If the identity or company boundary changed, clear tenant-owned session state before rendering the new tenant or loading its records.
7. Bind the newly resolved context to the current request/session boundary using a server-controlled mechanism. Do not store only a company display name as proof of authorization.
8. Only then load tenant-scoped records through the approved adapters. Every read, insert, update, export, analytics query, and notification event must use the resolver-issued context.
9. On logout, identity change, membership revocation, or any authorization failure, prevent the next protected render and invalidate tenant-owned state and any associated integration token/cache state.

## Cleanup helper contract

`clear_tenant_session_state(state)` removes only the explicit allowlist in `TENANT_SESSION_KEYS`. It deliberately preserves provider authentication objects and unknown keys. The caller must not assume that preserved keys are safe for tenant authorization; they are simply outside this helper's ownership.

The helper:
- does not validate identity or membership;
- does not select a company;
- does not load records or mutate database state;
- does not guarantee that dynamically named or newly introduced session keys are covered;
- is not currently called by `app.py`.

Any new tenant-owned session key must be added to the allowlist and its cleanup tests in the same change. Unknown keys should not be deleted automatically because doing so could erase provider-owned authentication state or unrelated Streamlit internals.

## Required tests before wiring

- Invalid/expired OIDC identity: old tenant records are cleared and no protected content is rendered.
- Membership lookup exception, empty result, disabled membership, duplicate membership, or invalid role: fail closed and clear stale tenant-owned state.
- A user with multiple memberships must select one of the freshly returned company IDs.
- Switching A → B clears A's messages, tickets, logs, KB, settings drafts, integration status, and token cache before B data is loaded.
- Switching B → A repeats the same boundary in reverse.
- Revocation between requests prevents access on the next protected request, even if the Streamlit browser session remains open.
- Two browser sessions for the same identity but different selected companies never share tenant-owned state.
- Authentication/provider-owned session keys are not accidentally deleted by the tenant cleanup helper.
- Every newly introduced tenant-owned session key is covered by the cleanup allowlist test.

## Activation gate

Do not wire this contract into `app.py` until the concrete server-only membership lookup transport and its schema/privileges are verified by an authorized administrator. Do not create an RPC, expose the private schema, run SQL, change grants/RLS, or use a service credential from the browser as a shortcut.

PR #20 must remain Draft and unmerged pending the full integration, historical-row ownership strategy, database enforcement review, and synthetic staging tenant A/B negative tests.
