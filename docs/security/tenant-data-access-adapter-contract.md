# Tenant Data-Access Adapter Contract

Date: 2026-12-29
Status: branch-only design contract; not wired to app.py and not production authorization.

## Purpose

Define the minimum contract for replacing the current unscoped ticket and audit-log calls. The adapter must be the only application path to tenant-owned data after multi-tenant activation. It must not infer authorization from organization names, session state, request fields, or record IDs.

## Required inputs

Every tenant-owned operation receives a resolver-issued `TenantContext` created from a validated server-side identity and exactly one owner-provisioned enabled membership.

- `company_id`: read only from the sealed context.
- `role`: read only from the sealed context; enforce least privilege per operation.
- Record identifiers and business data may come from the request, but never establish ownership.
- Missing, malformed, expired, or untrusted context: deny before making a database request.

Do not expose an API that accepts a bare `company_id` from app/UI callers.

## Operation contracts

| Existing path | Required adapter operation | Mandatory behavior |
|---|---|---|
| `save_ticket_to_cloud(ticket)` | `create_ticket(context, ticket)` | Build the insert payload from an allowlist; reject caller-supplied ownership fields; attach `company_id` from context. Do not use the current public/anon insert path for multi-tenant writes unless a separately reviewed database mechanism proves the tenant assignment is bound to authenticated identity. Never broaden anon grants or RLS. |
| `update_ticket_delivery(ticket_id, ...)` | `update_ticket_delivery(context, ticket_id, ...)` | Filter by both `ticket_id` and context-derived `company_id`; constrain writable status columns; verify exactly one returned row and verify its ID, company ID, and requested values. Zero or multiple rows is failure. |
| `load_cloud_tickets(limit)` | `list_tickets(context, limit)` | Always add mandatory `company_id=eq.<context company>`; clamp limits; never permit caller filters to replace or remove tenant scope. |
| `save_interaction(question, answer, status)` | `create_audit_log(context, ...)` | Attach trusted `company_id`; treat organization label as display metadata only; continue masking sensitive values before persistence. |
| `load_cloud_audit_logs(limit)` | `list_audit_logs(context, limit)` | Always filter by trusted `company_id`; select only required columns; clamp limits. |
| Gmail/webhook send and retry | `dispatch_tenant_event(context, event_id)` | Load destination and event using the same tenant filter; do not route from ticket organization text or browser-supplied destination; persist delivery status with tenant + event ID. |

## Database prerequisites (separate approval required)

1. Review a migration adding tenant ownership to tickets and logs, including foreign keys, indexes, nullability/staging strategy, and uniqueness constraints.
2. Keep historical rows without independently proven ownership quarantined/unassigned. Never backfill from `organization_name` or `company_name`.
3. Confirm a trusted membership lookup path for the private OIDC membership table. Do not assume private schemas are exposed through PostgREST.
4. Review grants and RLS as a separate security change. The service-role key bypasses RLS; therefore all server-side operations still require the context-derived filter.
5. Preserve anonymous ticket permissions exactly as they are until a separately reviewed replacement architecture is approved. In particular, do not add anon SELECT, UPDATE, or DELETE.

## Required adapter tests

Use synthetic tenants A and B and synthetic records only.

- Every operation rejects missing, malformed, or unsealed context before network access.
- Every list/read/update request includes the exact context-derived company filter.
- A cannot read or update B's ticket even when given B's known ticket ID.
- Caller-supplied `company_id`, role, membership, or destination fields are rejected or ignored according to a strict allowlist; they can never override trusted context.
- Update verifies exactly one row and verifies the returned tenant ID as well as the record ID.
- Alert dispatch and retries cannot load or send another tenant's events or destinations.
- Anonymous access remains unable to read or update tickets/logs.
- Existing single-tenant ticket creation, Gmail, webhook, multilingual, and security regressions continue to pass.

## Current stop condition

This contract is not an implementation and does not authorize production SQL, Supabase policy/secret changes, or deployment. The current app call sites remain unscoped and must not be represented as multi-tenant-safe. Keep PR #20 Draft and do not merge until the identity bridge, database ownership, adapter wiring, end-to-end isolation tests, and rollout gates are reviewed and approved.
