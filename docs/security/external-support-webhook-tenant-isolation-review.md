# External Support Webhook Tenant-Isolation Review

**Date:** 2026-12-30  
**Branch:** `security/tenant-isolation-implementation`  
**Status:** static code review; no live webhook or Make scenario was called.

## Scope reviewed

Reviewed the current `app.py` ticket persistence, Gmail notification, webhook dispatch, webhook connectivity test, and ticket-status update paths on this branch.

## Verified current behavior

### Ticket insert
`save_ticket_to_cloud` inserts into `public.nexora_tickets` using the configured public/anon key. The payload contains:
- `ticket_id`
- `created_at`
- `organization_name` (display/session value)
- `priority`
- `customer_issue` (masked and length-limited before this function is called)
- initial delivery and email status

It does not contain a trusted `company_id`. Existing anon INSERT-only permission must remain unchanged.

### Gmail alert
After a successful ticket insert, the app sends a notification to the configured Nexora alert inbox. This is an operator notification, not proof that an institution or customer-support agent received, read, or replied to the ticket.

### External webhook
After ticket insert, the app optionally POSTs this payload to `SUPPORT_WEBHOOK_URL`:
- `ticket_id`
- `created_at_utc`
- `organization` (from `st.session_state.company_name`)
- `priority`
- `issue` (the masked issue text)

The app checks that the configured URL begins with HTTPS and calls the endpoint. It does not attach a trusted `company_id`, tenant-scoped destination ID, verified membership context, or tenant-specific idempotency key to this payload. The organization value is a display/session value and must not be used by Make as an authorization boundary.

### Webhook connectivity test
The explicit connectivity test sends a synthetic `nexora.integration_test` event with no customer ticket attached. It verifies endpoint acceptance only; it does not verify tenant routing, queue isolation, deduplication, retry behavior, or access controls inside Make.

### Ticket status updates
The current `update_ticket_delivery` PATCH filters by `ticket_id` only and uses a server-side read key. It has no trusted `company_id` predicate. This is an existing live-app tenant-isolation blocker, not something the webhook can solve.

## Security implications

1. Do not treat `organization` / `organization_name` as tenant identity. It is editable/session display context.
2. Do not infer or attach `company_id` from the organization label, email, ticket ID, or webhook URL.
3. A single shared Make webhook/Data Store/Gmail destination may mix events from multiple organizations unless tenant partitioning, authorization, and deduplication are independently proven.
4. The current connectivity test does not establish Make scenario isolation or queue ownership.
5. Webhook acceptance is not proof of a human handoff, response, or SLA.
6. The current live ticket update path remains unscoped by company; it must be replaced by the approved tenant adapter before multi-tenant activation.

## Required evidence before enabling multi-tenant webhook dispatch

- Confirm the exact Make scenario, webhook, Data Store keys, deduplication logic, retry/error routes, and all downstream modules.
- Establish how a trusted server-side tenant context selects an approved tenant-specific destination. Do not let client payload fields select destinations.
- Use a server-generated, tenant-bound event identity/idempotency strategy; do not rely on ticket ID alone unless uniqueness and tenant binding are enforced.
- Ensure queue records, retries, dead-letter/error records, and logs are tenant-partitioned and inaccessible across tenants.
- Ensure notification destinations and secret references are provisioned/managed server-side per tenant, with revocation and audit controls.
- Test synthetic tenant A/B events, including wrong-tenant replay, duplicate delivery, retry, disabled membership, disabled destination, and unauthorized destination selection.
- Keep customer issue text minimized and masked; do not send secrets, credentials, payment-card data, or unnecessary personal data.
- Document retention/deletion and operator access for Make Data Store and execution logs.

## Safe next step

Review the actual Make scenario configuration and Data Store structure without changing them, then design a tenant-aware event contract. No live scenario was inspected in this static repository review, so Make-side isolation remains unverified.

## Change restrictions

No SQL, Supabase schema, grants, RLS/policies, secrets, production data, Make scenario, deployment, or `main` changes were made. PR #20 remains Draft and unmerged.
