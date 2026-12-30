# Tenant Notification Routing Contract

Date: 2026-12-29
Status: design-only branch artifact; not an approved database schema or production implementation.

## Purpose

Define the security conditions that must be met before Nexora sends a real ticket notification for more than one organization. The current Gmail and support-webhook paths are single-destination integrations and are not tenant-safe routing mechanisms.

## Trust boundaries

- The tenant identity must come from a validated identity-to-membership lookup and a resolver-issued `TenantContext`.
- `company_name`, `organization_name`, ticket text, request fields, and Streamlit session state are display or business data. They must never select a tenant, recipient, webhook URL, or credential.
- A tenant destination must be provisioned or changed only through an authenticated owner/admin workflow with an auditable approval trail.
- Destination secrets must remain server-side. Never put webhook credentials, Gmail tokens, or secret URLs in ticket rows, logs, browser state, prompts, or user-visible errors.

## Tenant-bound secret references

A destination record must not point to an arbitrary secret name. Its
server-side secret reference must be namespaced under the trusted tenant UUID,
for example `nexora/tenants/<company_id>/alerts`. The application must derive
the expected namespace from the resolver-issued `TenantContext.company_id`
and reject references outside that exact namespace. Never accept a secret
reference from a ticket, request payload, organization label, or browser
state. The secret store must separately enforce server-only access; a
tenant-prefixed name alone is not an authorization boundary.

## Required dispatch sequence

1. Resolve and validate the caller's identity and exactly one enabled membership.
2. Reject missing, ambiguous, disabled, or invalid tenant context before any network request.
3. Load the notification event using both its immutable event identifier and the resolver-derived `company_id`.
4. Load the active destination using the same trusted `company_id`; do not accept a destination from the request or ticket payload.
5. Confirm the destination type is explicitly enabled for that tenant and that the event type is allowed.
6. Dispatch through a server-side integration adapter with bounded timeout, redacted errors, and a stable idempotency key.
7. Persist the attempt/result against the same tenant and event; verify the returned row includes the expected event and tenant identifiers.
8. On any mismatch, missing row, duplicate row, lookup error, or destination ambiguity, fail closed and do not send.

## Data contract (conceptual only)

A future notification event may need:
- immutable event ID;
- trusted `company_id`;
- related ticket ID;
- event type from a strict allowlist;
- minimal payload or a reference to tenant-scoped ticket data;
- creation timestamp;
- idempotency key;
- dispatch status and attempt metadata.

A future destination record may need:
- immutable destination ID;
- trusted `company_id`;
- channel type (for example, approved email or webhook);
- server-side secret reference, never the secret itself;
- enabled/disabled state;
- allowed event types;
- owner/admin audit metadata and timestamps.

These are design fields, not assertions that corresponding tables or columns currently exist. Do not create migrations or wire code against this conceptual contract until the actual Supabase schema, grants, RLS, secret storage, and server-only lookup mechanism have been reviewed and separately approved.

## Channel-specific requirements

### Email

- A single global `SUPPORT_ALERT_TO` value is not tenant-specific routing.
- The recipient must come from the active, tenant-owned destination record.
- Avoid including unnecessary customer details; use the minimum approved ticket information.
- Do not mark an alert as sent until the provider response is checked and the result is persisted.

### Support webhook

- The webhook URL and authentication material must come from a server-side secret reference associated with the trusted tenant destination.
- Never route using `st.session_state.company_name`, an organization label, or a URL supplied in the request.
- Sign or authenticate outbound events where supported; include an event ID and timestamp to support replay protection and deduplication.
- Keep integration-test events synthetic and free of customer data.

## Required negative tests in staging

- Missing or invalid tenant context causes zero email/webhook calls.
- Tenant A cannot load Tenant B's event or destination, even when event/ticket identifiers are known.
- A caller cannot override `company_id`, destination ID, recipient, webhook URL, channel, or secret reference.
- Disabled, duplicate, malformed, or cross-tenant destination records cause no dispatch.
- Retry with the same idempotency key does not create duplicate delivery.
- Provider errors and database errors do not leak credentials or customer data.
- An update response with the wrong tenant/event ID is rejected.
- Concurrent attempts preserve tenant and idempotency boundaries.

## Current state and release gate

- Existing Gmail behavior uses a configured single recipient.
- Existing real-ticket webhook routing includes an organization display value from session state.
- No verified tenant-owned destination table or server-only destination lookup has been established.
- No production or staging notification routing integration test has been performed for this contract.

Therefore, keep current single-tenant behavior unchanged and do not claim multi-tenant notification readiness. Do not run SQL, change Supabase RLS/grants/secrets, send test messages to real customers, merge PR #20, or deploy based on this design note. A separate review and explicit approval are required before schema or integration changes.
