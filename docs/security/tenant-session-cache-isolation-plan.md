# Tenant Session, Cache, and Company-Switch Isolation Plan

**Status: design checklist only.** This document does not modify the live app, clear user sessions, change cache behavior, or activate multi-tenant access.

## Why this is a release blocker

A correct database filter is not enough if Streamlit session state, cached data, background work, or notification retries can carry one company's information into another company's view. The current app uses `st.session_state.company_name` as display/prompt context and stores Institution Settings and Knowledge Base content in session state. That value is not an authorization identity.

## Required request boundary

Before multi-tenant activation:

1. Validate the current server-side OIDC session and exact issuer + subject.
2. Resolve active company memberships through the approved server-only lookup.
3. Require explicit selection if the identity has multiple memberships.
4. Revalidate the selected company against the fresh trusted membership result.
5. Create a resolver-issued tenant context; never create it from a form field, query parameter, cookie, display label, or cached company selector.
6. If identity, membership, selection, or lookup fails, deny access before tenant-owned data or notification calls.

A company selector is untrusted input. It can request a company choice but cannot authorize it.

## Session-state rules

- Keep authentication claims and trusted tenant context separate from display labels.
- Treat `company_name`, `organization_name`, and other labels as presentation-only.
- Do not store raw OIDC tokens, refresh tokens, service-role keys, or secrets in ordinary session state.
- On logout, identity change, membership revocation, or company switch, invalidate tenant-specific session values before rendering the next tenant's data.
- Clear ticket lists, audit history, settings, KB drafts, selected record IDs, search results, notification previews, and any tenant-specific derived summaries on a switch.
- Re-resolve membership and construct a new tenant context after a switch; do not mutate the old context's company ID.
- Do not let browser-supplied state restore a previous tenant's authorization context.

## Cache rules

- Audit every `st.cache_data`, `st.cache_resource`, memoization, module-level variable, singleton, and background-job queue for tenant-owned data.
- Prefer not to cache sensitive tenant records until the isolation behavior is explicitly tested.
- If tenant data is cached, the cache key must include a server-derived tenant identity/context boundary and all relevant authorization dimensions; a display name or caller-supplied company ID is not sufficient.
- Never cache a mutable authenticated client or request context globally if it can be reused across users or companies.
- Do not treat a cache key as an authorization check: revalidate tenant context before serving cached data.
- Ensure revocation and company-switch paths cannot continue serving stale cached records.
- Avoid caching secrets or resolved notification destinations in shared cache.

## Background work and notifications

- Every queued task must carry a server-issued, immutable tenant reference and a minimal event identifier; it must not rely on whichever company happens to be selected later in a Streamlit session.
- Before processing, reload the event and destination under the same trusted tenant context and recheck ownership, enabled state, approved event type, and idempotency.
- Retries must preserve the original tenant binding and must never fall back to a global/default destination.
- Do not put customer payloads, email addresses, webhook URLs, or credentials into broadly readable queue metadata or logs.
- A tenant switch in the UI must not alter the tenant identity of an already accepted event.

## Required staging tests

Use synthetic tenants A and B only. Record expected and actual outcomes without real customer data.

| Scenario | Required outcome |
|---|---|
| A loads tickets, then switches to B | A's ticket list is absent before B data is rendered |
| A opens audit history, then switches to B | A's logs and derived summaries are cleared |
| A edits KB/settings draft, then switches to B | A's draft cannot appear in B's form or save operation |
| A selects a known B ticket ID | Request denied; no B data returned or changed |
| Browser submits a company ID not in membership | Denied before database/network access |
| Membership is revoked while session is open | Next protected operation denies; stale cached data is not served |
| Same user belongs to A and B | Explicit selection; each selection rebuilds trusted context and role |
| Two users use the same cached query | No cross-user or cross-tenant cache reuse |
| A notification is queued, then user switches to B | Retry remains bound to A's verified event and destination |
| Invalid/expired identity | Tenant-owned cache and data are not rendered |

## Implementation gate

Do not wire this plan into `app.py` until:
- The exact OIDC → Supabase Auth user mapping and membership lookup are verified.
- The trusted tenant context boundary is integrated.
- Every live ticket/log/settings/KB/notification path has a reviewed tenant-scoped adapter and approved schema.
- Cache and session invalidation have explicit tests.
- Staging A/B negative tests pass, including concurrent sessions and membership revocation.

Keep PR #20 Draft and unmerged. No SQL, Supabase policy/grant/secret changes, production data changes, deployment, or `main` changes are authorized by this plan.
