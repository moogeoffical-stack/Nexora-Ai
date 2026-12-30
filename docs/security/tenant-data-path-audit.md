# Tenant data-path audit

**Status: branch-only audit; implementation blocked pending verified identity mapping and approved schema design.**

This document records repository behavior on `security/tenant-isolation-implementation`. It is not a production readiness statement. No Supabase SQL, schema, grants, RLS policies, secrets, or deployment settings were changed.

## Verified repository behavior

| Path | Current behavior | Tenant-isolation gap |
|---|---|---|
| Ticket creation | `save_ticket_to_cloud()` inserts through the publishable/anon key into `public.nexora_tickets`; payload contains ticket ID, timestamp, organization name, priority, issue, delivery status, and email status. | No trusted `company_id` is included. Organization text is not an authorization boundary. |
| Ticket status update | `update_ticket_delivery()` uses the server-side read key and filters only by `ticket_id`; it expects exactly one returned row. | No trusted tenant predicate is present. A ticket ID alone must not authorize a cross-tenant update. |
| Ticket reads | `load_cloud_tickets()` reads the latest rows with no tenant filter. | The query is global rather than tenant-scoped. |
| Audit-log creation | `save_interaction()` inserts company display text, query, and response into `public.nexora_logs`. | No trusted `company_id` is written. Display text is not an ownership key. |
| Audit-log reads | `load_cloud_audit_logs()` reads the latest rows with no tenant filter. | The query is global rather than tenant-scoped. |
| UI rendering | The analytics page calls the global ticket and audit-log loaders. | UI visibility currently follows global loader results, not a verified tenant context. |

## Identity and membership boundary

- The existing Google sign-in gate in `nexora_auth.py` checks a server-side email allowlist. It does not resolve a company membership.
- `tenant_identity_bridge.py` and `tenant_access.py` provide fail-closed primitives, but `app.py` does not wire them into the request flow.
- The user-shared Supabase dashboard screenshots show `public.company_members` with UUID identifiers and a membership row containing `company_id`, `user_id`, and role `owner`. The available screenshots do not prove the foreign-key definition or a mapping from Google OIDC `iss + sub` to Supabase Auth `user_id`.
- A Google OIDC `sub` must not be treated as the Supabase Auth UUID. Do not infer a mapping from email, company name, or matching-looking values.
- The proposed `private.company_oidc_memberships` SQL remains a draft only. The project dashboard observation records `private` as unexposed; keep it unexposed. Effective grants/default privileges and a safe server-only lookup route remain unverified.

## Historical data

Existing ticket and log rows must not be assigned to a company by guessing from `organization_name` or `company_name`. Any backfill requires a separately reviewed, authoritative ownership source and an explicit migration plan. Until then, legacy rows must not be presented as tenant-owned records.

## Safe implementation sequence

1. **Verify identity mapping** using the validated server-side OIDC issuer and subject, plus an administrator-approved membership provisioning process. Require exactly one enabled membership and fail closed on missing, duplicate, disabled, malformed, or lookup-error results.
2. **Review database access**: confirm actual table definitions, foreign keys, RLS, grants, default privileges, exposed schemas, and the least-privilege server-only lookup mechanism. Do not expose `private`; do not broaden anon/authenticated access.
3. **Approve tenant ownership columns and migration** for tickets and logs. Do not execute SQL as part of this audit.
4. **Create a sealed tenant context** only after identity and membership validation. Never accept company IDs or roles from browser/session input.
5. **Scope every operation**: ticket insert, ticket read, ticket status update, audit-log insert, audit-log read, exports, alerts, webhooks, caches, and background jobs. Ticket status updates must include both trusted tenant ownership and ticket identity.
6. **Handle legacy rows explicitly** without guessing ownership; isolate or omit unassigned records from tenant views.
7. **Add cross-tenant tests** proving company A cannot read or update company B data, alongside fail-closed tests for identity and database failures.

## Preserved safeguards and non-goals

- Preserve the existing anon ticket INSERT-only permission. Do not add anon SELECT, UPDATE, or DELETE.
- Keep service-role credentials server-side only; never place them in browser code, repository files, or chat.
- Do not weaken RLS or expose private membership data to client roles.
- Do not merge PR #20, touch `main`, execute production SQL, change secrets, or deploy as part of this work.
- This audit does not establish multi-tenant readiness and does not authorize onboarding additional companies.


## Additional export and outbound-notification review (2026-12-30)

The current `app.py` implementation also contains these paths:

| Path | Current behavior | Tenant-isolation requirement |
|---|---|---|
| Transcript export | The workspace exports the current Streamlit session's displayed messages to a text file. | Keep it limited to the authenticated session and never populate it from a global conversation query. Once tenant context is integrated, verify the session cannot be reused across identities or companies. |
| Support webhook | When configured, the app posts the newly created ticket ID, timestamp, organization display name, priority, and issue text to one configured HTTPS webhook. | Treat this as an external data disclosure. Before multi-tenant activation, define approved per-tenant destinations or an explicitly approved central processor, authenticate/sign requests, and ensure retries/status updates retain the same trusted tenant ownership. |
| Gmail notification | Ticket email delivery uses the configured Nexora inbox integration. | Confirm the recipient, tenant routing, and data-minimization policy before sending tenant-specific customer content; a global inbox must not imply that all tenants have consented to a shared processor. |
| Ticket status update after notification | Email/webhook outcomes call the existing update helper, which currently filters only by ticket ID. | The update must require both the trusted company ID and ticket ID, and must fail closed if either is missing or if the returned row count is not exactly one. |

The transcript export is currently session-local, but that fact alone does not establish tenant isolation for the cloud ticket/log tables. Webhook and email delivery are outbound paths and must be included in the tenant threat model, not treated as harmless UI features.

## Implementation gate reaffirmed

The current application still has no trusted tenant context in its main request flow. Do not add a guessed `company_id`, derive ownership from organization display text, or activate a permissive default tenant. The next implementation step remains blocked on a verified server-side identity-to-membership lookup and a reviewed database ownership/access design. Until those exist, global cloud ticket and audit-log views must not be represented as tenant-isolated.


## Institution settings and Knowledge Base review (2026-12-30)

The current Settings tab writes the organization display name, AI policy text, and uploaded/edited Knowledge Base content to the current Streamlit `session_state` only. The UI explicitly reports that the profile is saved for the session. The current branch does not persist these settings or documents to a tenant-owned Supabase table. This avoids claiming that a shared database-backed institution profile already exists, but it also means settings and approved Knowledge Base content are not durable across sessions and are not a completed multi-tenant feature.

The branch contains tenant-scoped settings and Knowledge Base filter/payload builders in `tenant_data_access.py`, including owner/admin write restrictions and published-document filtering for agents. These are contract helpers only: no settings/KB database adapter or app integration is present. Before enabling persistent settings or KB for multiple companies, add reviewed ownership columns/constraints and server-side tenant predicates to every read, insert, update, and delete path; ensure draft documents are not exposed to agents; and test cross-tenant access against a staging database.

## Current implementation boundary

- Ticket and audit-log cloud operations in `app.py` remain globally queried or unscoped as described above.
- Settings and KB currently remain session-local rather than persistent tenant records.
- Tenant helper tests use synthetic in-memory rows and do not verify Supabase policies, PostgREST grants, or database isolation.
- The latest GitHub Actions check for commit `f4e19f1e36a140217b1f572bbf22f51860ef8db3` completed successfully. That validates the repository's configured CI checks only; it does not validate live database or tenant isolation.
