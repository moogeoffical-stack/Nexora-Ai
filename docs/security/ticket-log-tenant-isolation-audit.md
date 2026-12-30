# Ticket and Audit-Log Tenant Isolation Audit

Date: 2026-12-29
Scope: branch-only source review of `app.py` on `security/tenant-isolation-implementation`.
Status: findings and remediation plan only. No production database, Supabase policy, secret, or live integration was changed.

## Executive finding

The tenant access primitives in this branch are not yet connected to ticket or audit-log persistence. The current persistence paths therefore do not establish company-level isolation. Nexora must not be described or onboarded as multi-tenant-ready until the data model, trusted membership lookup, and every read/write/notification path are integrated and tested.

## Confirmed code paths

| Function | Current behavior | Tenant-isolation gap |
|---|---|---|
| `save_ticket_to_cloud(ticket)` | Inserts into `nexora_tickets` with the public/anon key. Payload contains ticket ID, timestamp, organization display name, priority, issue, and statuses. | No trusted `company_id`; editable/display organization name is not authorization. Existing anon INSERT-only RLS must not be weakened. |
| `update_ticket_delivery(ticket_id, ...)` | Uses server-side Supabase read key and filters by `ticket_id`; verifies exactly one returned row. | No trusted `company_id` filter. A globally unique-looking ticket ID is not a tenant boundary. |
| `load_cloud_tickets(limit)` | Uses server-side key and reads ticket rows without a tenant filter. | Can return records across organizations if multiple organizations share this database. |
| `save_interaction(question, answer, status)` | Writes logs with `company_name` from Streamlit session state using the public key. | Session/display company name is user-editable state, not a trusted tenant identity; no `company_id`. |
| `load_cloud_audit_logs(limit)` | Uses server-side key and reads logs without a tenant filter. | Can return audit records across organizations. |

## Related notification risk

Ticket email and webhook payloads use the ticket's organization display value. Before multi-company use, notification recipients, webhook destinations, event authorization, retries, and delivery-status updates must all be derived from the authenticated tenant's server-side configuration. A successful webhook acceptance is not proof that a human agent responded.

## Required integration design

1. Authenticate the user and resolve exactly one enabled company membership using the server-only issuer/subject lookup design. Never accept issuer, subject, company ID, role, or enabled state from browser/session input.
2. Obtain a sealed `TenantContext` from the trusted resolver for every request that touches tenant data.
3. Add a reviewed tenant ownership model for tickets and logs (including a `company_id` column and appropriate constraints/indexes). This requires a separately reviewed schema migration; do not infer historical ownership from `organization_name` or `company_name`.
4. For new ticket inserts, attach only the trusted context's company ID. Keep the existing anon INSERT-only policy unchanged unless a separate security review explicitly approves a replacement architecture. Do not add public SELECT, UPDATE, or DELETE access.
5. For server-key reads and updates, apply the trusted company filter on every request, including record-ID updates. Reject caller-supplied company filters and fail closed when context is missing or malformed.
6. Apply the same tenant scope to audit logs, settings, knowledge bases, exports, caches, background jobs, email alerts, and webhooks.
7. Treat old rows with unknown ownership as unassigned/quarantined until an independently verified mapping exists. Do not automatically assign them based on editable company-name text.
8. Keep service-role credentials server-side only. A service-role key bypasses RLS and therefore makes application-level tenant filtering security-critical.

## Required tests before any multi-tenant claim

- Tenant A cannot list, fetch, update, export, or receive notifications for Tenant B records.
- Same ticket/record ID presented under the wrong tenant returns no data and makes no update.
- Missing, expired, disabled, duplicate, malformed, or wrong-issuer membership fails closed.
- Anonymous callers cannot read or update tickets/logs; existing INSERT-only behavior remains unchanged.
- No self-enrollment, browser-supplied company ID, role escalation, or organization-name spoofing can grant access.
- Alerts, webhooks, retries, audit logs, caches, and background jobs remain tenant-scoped.
- Existing single-tenant workflows and security regression tests continue to pass.

## Safe current product wording

Until the integration and database migration are reviewed and verified, describe the current build as a single-organization/demo deployment with tenant-isolation primitives under development. Do not claim support for isolated multi-company data or 1,000+ tenants.
