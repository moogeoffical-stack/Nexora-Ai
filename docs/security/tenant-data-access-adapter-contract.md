# Tenant Data-Access Adapter Contract

Date: 2026-12-29
Status: branch-only design contract; not wired to app.py and not production authorization.

## Purpose

Define the minimum contract for replacing the current unscoped ticket, audit-log, institution-settings, and knowledge-base paths. The adapter must be the only application path to tenant-owned data after multi-tenant activation. It must not infer authorization from organization names, session state, request fields, or record IDs.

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
| Institution profile and policy settings | `get_institution_settings(context)` / `update_institution_settings(context, patch)` | Read and write only the context tenant's single settings record. Restrict writes to owner/admin; use a strict field allowlist and validate lengths/types. Company name, support contact display text, locale, and approved policy text are configuration data, never identity. Reject company IDs, roles, membership state, webhook URLs, tokens, passwords, API keys, and arbitrary secret fields from generic settings patches. Use server-side secret references and a separately reviewed secret-management path for credentials. |
| Knowledge Base content | `list_knowledge_documents(context, ...)`, `upsert_knowledge_document(context, ...)`, `delete_knowledge_document(context, document_id)` | Every operation filters by trusted company ID. Restrict create/update/delete to owner/admin unless a reviewed role policy says otherwise; agents may receive read-only published content. Validate document IDs, content type, size, and status. Draft/published state and publication changes must be authorized and audited. Retrieval must search only the active tenant's published documents; never use a global fallback that can return another tenant's content. |
| Gmail/webhook send and retry | `dispatch_tenant_event(context, event_id)` | Load destination and event using the same tenant filter; do not route from ticket organization text or browser-supplied destination; persist delivery status with tenant + event ID. |

## Settings and Knowledge Base data-model requirements

The following are logical records, not approved physical table names or a migration:

- Institution settings: one active settings record per company, keyed by immutable `company_id`; include a version or updated-at marker for concurrency and audit.
- Knowledge Base: documents keyed by immutable document ID and `company_id`; include status, content version, created/updated metadata, and publication metadata. Enforce tenant-scoped uniqueness only where needed.
- Do not store credentials or raw API tokens in either record type. Store only references to server-managed secrets.
- Do not silently copy the current Streamlit session-state profile/Knowledge Base into durable records. A separately reviewed owner-confirmation and migration process is required.
- Historical or imported content without verified ownership remains unassigned/quarantined until its owner is independently confirmed.

## Database prerequisites (separate approval required)

1. Review a migration adding tenant ownership to tickets, logs, settings, and knowledge documents, including foreign keys, indexes, nullability/staging strategy, and uniqueness constraints.
2. Keep historical rows without independently proven ownership quarantined/unassigned. Never backfill from `organization_name`, `company_name`, or editable session state.
3. Confirm a trusted membership lookup path for the private OIDC membership table. Do not assume private schemas are exposed through PostgREST.
4. Review grants and RLS as a separate security change. The service-role key bypasses RLS; therefore all server-side operations still require the context-derived filter.
5. Preserve anonymous ticket permissions exactly as they are until a separately reviewed replacement architecture is approved. In particular, do not add anon SELECT, UPDATE, or DELETE.

## Required adapter tests

Use synthetic tenants A and B and synthetic records only.

- Every operation rejects missing, malformed, or unsealed context before network access.
- Every list/read/update/delete request includes the exact context-derived company filter.
- A cannot read or update B's ticket even when given B's known ticket ID.
- A cannot read or modify B's institution settings or Knowledge Base, including when document IDs are guessed or reused.
- An unpublished or deleted document is never returned by normal Knowledge Base retrieval.
- Caller-supplied `company_id`, role, membership, destination, or secret fields are rejected or ignored according to a strict allowlist; they can never override trusted context.
- Update verifies exactly one row and verifies the returned tenant ID as well as the record ID.
- Alert dispatch and retries cannot load or send another tenant's events or destinations.
- Anonymous access remains unable to read or update tickets/logs/settings/Knowledge Base.
- Existing single-tenant ticket creation, Gmail, webhook, multilingual, and security regressions continue to pass.

## Current stop condition

This contract is not an implementation and does not authorize production SQL, Supabase policy/secret changes, or deployment. The current app call sites remain unscoped and must not be represented as multi-tenant-safe. Keep PR #20 Draft and do not merge until the identity bridge, database ownership, adapter wiring, end-to-end isolation tests, and rollout gates are reviewed and approved.
