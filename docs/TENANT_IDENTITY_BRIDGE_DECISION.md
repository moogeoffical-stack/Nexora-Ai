# Nexora AI identity bridge — decision record

## Status
Design only. This record does not authorize production changes, SQL execution, Supabase policy changes, or deployment.

## Current facts
- The Streamlit gate accepts a logged-in Google identity only when its email is verified and on the explicit server-side allowlist.
- The gate currently reads `email`, `email_verified`, and `sub`; it does not validate or compare the OIDC issuer (`iss`).
- The tenant resolver requires an exact issuer + subject pair and a single enabled membership row. It is not wired to the app or database.
- Existing `company_members.user_id` represents a Supabase Auth user UUID. A Google OIDC `sub` is not interchangeable with `auth.uid()`.
- Existing tickets and logs do not have a trusted `company_id`.
- `requirements.txt` declares `streamlit[auth]` without a version pin, so the exact deployed Streamlit version is not established by the repository.

## Streamlit issuer-claim evidence
The current official Streamlit `st.user` API documentation describes the object as exposing OIDC identity-token claims and shows Google's `iss` claim (example: `https://accounts.google.com`) alongside `sub`, `email`, and `email_verified`. It also documents dict-style and attribute access.

Reference: https://docs.streamlit.io/develop/api-reference/user/st.user

This confirms that the documented Streamlit API supports reading `iss`; it does not prove which Streamlit version is running in the deployed Nexora app, nor does it independently validate the deployed runtime's claim values. Before application wiring, pin and test a supported Streamlit version and verify the actual authenticated claim shape without displaying or logging tokens or personal claim data.

## Safe bridge direction
For the current Streamlit-native Google sign-in architecture, the candidate bridge is a server-only membership lookup keyed by the exact validated OIDC `iss` + `sub`. Membership rows must be provisioned by an owner-controlled process. The browser, session state, organization name, email domain, and user-supplied IDs must never create or select a tenant membership.

The remaining infrastructure blocker is the private-schema lookup path in the actual Supabase project. Do not assume PostgREST exposes the private schema. If private-schema access is not supported, design a narrowly scoped server-only database function or trusted database connection and review its privileges. Also define owner provisioning, disable/revoke, transfer, and recovery procedures.

## Authorization invariants
- Exactly one active membership must match (issuer, subject); zero or multiple matches deny access.
- The tenant ID and role come only from the trusted membership record.
- The issuer must equal a server-configured expected issuer and the subject must come from the validated login session.
- No authorization by email equality, email domain, display company name, URL parameter, form field, or session-supplied company ID.
- Service-role credentials remain server-side; every operation must still use the resolved tenant ID.
- No public SELECT/UPDATE/DELETE policy is introduced for tickets or logs.

## Application rollout order
1. Pin and test the supported Streamlit authentication version; validate issuer + subject handling in isolated tests.
2. Confirm and review the private-schema membership lookup mechanism; do not execute the draft SQL in production.
3. Complete and test the issuer/subject identity bridge in isolation.
4. Review and approve a schema migration adding tenant ownership to tickets and logs. Legacy ownership must be proven, never guessed from organization labels.
5. Update ticket/log inserts, reads, and ticket status updates to require the resolved tenant context.
6. Make institution settings and knowledge bases tenant-owned.
7. Scope exports, Gmail alerts, and webhook events to the resolved tenant.
8. Test two synthetic tenants and prove cross-tenant reads/updates fail, including attempts with known record IDs.
9. Re-run existing regression tests and review the complete diff before any production approval.

## Explicitly out of scope
- No merge to `main`.
- No production SQL or schema migration.
- No Supabase RLS or policy changes.
- No Secrets or credential changes.
- No multi-tenant readiness claim until end-to-end isolation is proven.


## Mandatory multi-company isolation standard (including 1,000+ companies)

Nexora must enforce tenant isolation as a security invariant, not as a UI convention or a company-name filter. The target architecture must support at least 1,000 company tenants without weakening isolation. The number 1,000 is a capacity target to validate with load and concurrency tests; it is not a claim of current production readiness.

### Non-negotiable data rules
- Every tenant-owned record must carry a non-null, immutable `company_id` from a trusted server-resolved tenant context. This includes tickets, logs, institution settings, knowledge-base records, exports, and alert/outbox events.
- A client must never choose or override `company_id`, role, membership, or record ownership through a form, URL, chat message, request body, or Streamlit session state.
- Every read, insert, update, delete, search, export, and background job must be scoped to the resolved `company_id`. Knowing another tenant's ticket ID must not grant access.
- Ticket status updates must match both the ticket ID and the trusted company ID. A server/service credential does not remove the requirement to scope every query.
- Logs and diagnostics must not leak another tenant's customer content, credentials, payment details, or secrets.
- Gmail and webhook delivery must use the tenant ID stored with the event; never route using an editable display company name.
- Cross-tenant access is denied by default. Missing identity, missing membership, disabled membership, duplicate membership, unknown tenant, or ambiguous ownership must fail closed.

### Isolation layers
1. Identity: validate the OIDC issuer and subject from the authenticated server-side session; resolve one owner-provisioned active membership.
2. Application: pass a trusted tenant context to every data-access function; avoid unscoped helper functions.
3. Database: add tenant ownership with reviewed migrations and enforce tenant scoping using appropriate database constraints and policies. Do not weaken current anon INSERT-only ticket protections or expose public ticket/log reads.
4. Operations: isolate scheduled tasks, exports, email alerts, webhooks, caches, and support tooling by tenant.
5. Monitoring: audit access decisions and tenant-scoped operations without recording secrets or unnecessary customer data.

### Required security acceptance tests
- Create two or more synthetic tenants and distinct test identities.
- Tenant A cannot list, search, read, update, delete, export, or infer Tenant B records, including when given a known ticket ID.
- Tenant A cannot change Tenant B ticket status, settings, KB, or alert destinations.
- Missing, forged, disabled, duplicate, and role-escalated identities are denied.
- Anonymous/public callers cannot read or mutate protected tenant records.
- Background jobs, Gmail alerts, webhook retries, logs, and caches cannot cross tenant boundaries.
- Existing ticket creation, database persistence, email, webhook, security, and multilingual regressions continue to pass.
- Run concurrency and load tests at the 1,000-tenant target, including simultaneous ticket traffic, and measure latency, database load, queue isolation, and error handling.

No production rollout or multi-tenant readiness claim is permitted until all applicable acceptance tests pass and the full migration, policies, app changes, and operational controls receive explicit review and approval.


## Branch-only implementation checkpoint (2026-12-29)
- Added a pure `is_trusted_oidc_issuer(issuer, expected_issuer)` helper to `nexora_auth.py`. It requires an exact non-empty string match and rejects missing/non-string values.
- Added unit tests for exact match, unexpected issuer, missing/non-string values, and whitespace-mismatched issuer values.
- This helper is not yet wired into `require_nexora_access` or `app.py`. It does not prove which claims the deployed Streamlit runtime exposes and does not replace OIDC token validation by Streamlit.
- `requirements.txt` remains unpinned. Do not enable this helper in the live authentication flow until the deployed Streamlit version and the authenticated `st.user.iss` claim are verified without logging tokens or personal claim data.
- The membership SQL remains draft-only; no SQL, Supabase policy, RLS, secret, or production changes were made.
