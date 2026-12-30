# Historical Records and External Automation Isolation Plan

Date: 2026-12-30
Status: branch-only design and source review; no database, Make, Gmail, webhook, or production changes.

## Purpose

Define how Nexora should handle existing tickets/logs and external automation before enabling more than one company. This is a stop-safe plan, not a migration or a claim that historical data has been assigned.

## Evidence from the current application

The reviewed `app.py` paths show:

- Ticket inserts write `ticket_id`, timestamp, `organization_name`, priority, issue, and delivery fields to `nexora_tickets`. They do not write a trusted tenant UUID.
- Ticket delivery updates filter by `ticket_id` only. The current update path has no tenant filter.
- Ticket list reads use a server-side key without a tenant filter.
- Audit-log inserts write `company_name` from Streamlit session state, plus masked query/answer text. They do not write a trusted tenant UUID.
- Audit-log list reads use a server-side key without a tenant filter.
- Ticket email uses the configured `SUPPORT_ALERT_TO` destination. The optional webhook payload contains organization display text from session state.
- Existing ticket/log display labels and IDs therefore do not prove ownership by a company.

These are source-code observations only. They do not establish the current live database row contents or any real historical ownership.

## Historical records: quarantine-first rule

1. Treat every pre-tenant ticket and audit-log row as **ownership unverified** until an independent source proves its company.
2. Do not assign ownership from `organization_name`, `company_name`, issue text, email address/domain, ticket ID prefix, creation date, or the current Streamlit session.
3. Do not bulk-backfill a `company_id` based on display labels or assumptions.
4. Keep unverified rows out of tenant-scoped customer views, exports, analytics, and notification jobs. If a future approved design needs access to them, expose them only through a restricted administrator review workflow with explicit “unassigned / ownership unverified” status.
5. Any future assignment must have evidence external to the editable row, a named approver, a documented source/reference, a timestamp, and an auditable decision. Ambiguous or conflicting evidence remains quarantined.
6. Do not delete, rewrite, or silently transfer historical records as part of this branch-only work. Retention/deletion requires a separate approved policy and change plan.

No new table, column, status field, or migration is assumed by this plan.

## External automation boundary (Make, Gmail, support webhook)

The current repository shows a single configured Gmail destination and an optional webhook path. The user's Make scenario is a separate external system; this repository review did not inspect its live scenario, data store, queue contents, credentials, or run history.

Before any multi-company use, an authorized operator must separately review the external automation configuration without exposing tokens or customer payloads:

- Identify every webhook trigger, queue/data store, router/filter, Gmail module, retry/error handler, and downstream destination.
- Determine whether webhook events contain only synthetic test data or real ticket/customer details; minimize payloads to the required event ID and approved fields.
- Do not route by organization display name, email domain, user-supplied company ID, ticket text, or webhook URL supplied in an event.
- A webhook acceptance (including HTTP 200) proves only that the endpoint accepted a request; it does not prove a human responded or that the event was tenant-isolated.
- Treat Make queues, retries, dead-letter/error stores, execution history, and deduplication keys as data stores that need the same tenant boundary and retention review.
- A retry must preserve the original trusted tenant/event binding. Never re-resolve the tenant from mutable ticket text during retry.
- Use a stable idempotency key and ensure duplicate delivery cannot notify another tenant or produce duplicate customer messages.
- Keep destination credentials in the external platform's protected connection/secret facility. Never copy credentials into GitHub, ticket rows, prompts, logs, or this chat.
- Use a separate synthetic staging scenario and test-only inbox/webhook sink for negative tests. Do not send test messages to real customers.

Until a tenant-owned event and destination lookup exists and is verified, keep the current single-organization notification behavior and do not represent Make/Gmail/webhooks as tenant-specific.

## Required staging acceptance tests

Use two synthetic tenants and synthetic records only:

1. Historical records with no independently verifiable owner remain unavailable to both tenant users and are visible only to the approved restricted review path, if one is implemented.
2. Tenant A cannot list, read, update, export, or trigger an alert for Tenant B's ticket, even when A knows the ticket/event identifier.
3. An event with a missing, malformed, disabled, ambiguous, or mismatched tenant context causes zero outbound calls.
4. Changing an organization display label, email domain, ticket text, or request payload cannot change the destination tenant or recipient.
5. A retry uses the same trusted tenant/event binding and idempotency key; repeated attempts do not create duplicate notifications.
6. Make execution history, queue items, errors, and retries do not expose one tenant's payload to another tenant or to unauthorized operators.
7. Provider failure, timeout, and database persistence failure do not mark an alert as delivered and do not leak secrets or sensitive content.
8. Tenant switching, membership revocation, and stale queued jobs are denied or safely cancelled.

Record only redacted outcomes, synthetic identifiers, and pass/fail evidence.

## Stop conditions and change control

Do not proceed to live app wiring or multi-tenant onboarding until:
- the OIDC issuer+subject to Supabase Auth user mapping is independently verified;
- the server-only membership lookup transport and effective database grants are reviewed;
- ticket/log ownership schema and trusted write path are separately approved;
- historical ownership disposition is approved;
- all live data paths, Make queues/retries, Gmail, webhooks, caches, and exports are tenant-scoped;
- two-tenant staging negative tests pass.

This document does not authorize SQL, Supabase schema/grant/RLS changes, secret changes, Make scenario edits, Gmail sends, production traffic changes, deployment, or PR merge. Keep PR #20 Draft and unmerged.
