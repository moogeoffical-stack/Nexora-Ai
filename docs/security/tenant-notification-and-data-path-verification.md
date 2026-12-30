# Tenant notification and data-path verification

Date: 2026-12-29
Status: branch-only code review; no application, database, policy, secret, or deployment changes.

## Scope

Verified the current `app.py` implementation at branch head
`5358a4fc7122bf377c4c5ec7bd5591b1426abefd`. This note records observed
behavior and does not authorize production activation.

## Verified call-path findings

| Path | Observed behavior | Multi-tenant requirement not yet met |
|---|---|---|
| Ticket insert | `save_ticket_to_cloud` inserts with the public/anon key; payload includes ticket ID, timestamp, organization display name, priority, issue and delivery statuses. No trusted `company_id`. | Must not use editable organization text as ownership. A separately reviewed authenticated write mechanism must bind trusted tenant ownership; preserve anon INSERT-only RLS. |
| Ticket status update | `update_ticket_delivery` uses a server-side key and filters by `ticket_id` only. It checks that exactly one row is returned and that ticket ID and requested status values match. | The response check is useful for single-tenant integrity, but it does not scope the update by tenant or verify a returned `company_id`. Require both ticket ID and resolver-derived company ID, then verify both in the response. |
| Ticket list | `load_cloud_tickets` uses a server-side key and limits results, but has no tenant filter. | Every list/read must include trusted `company_id`; service-role use does not remove this requirement. |
| Audit-log insert | `save_interaction` masks query/answer content, then inserts using the public/anon key with `company_name` from Streamlit session state. No trusted `company_id`. | Preserve masking, but attach ownership only from trusted server context through an approved write path. |
| Audit-log list | `load_cloud_audit_logs` uses a server-side key and a bounded limit, but has no tenant filter. | Every read must include trusted `company_id`. |
| Gmail alert | `send_gmail_message` sends to the configured `SUPPORT_ALERT_TO`; `send_ticket_email` includes the ticket's organization display label. | A single configured inbox is not tenant-specific routing. Before multi-tenant dispatch, load an approved destination and event under the same trusted tenant context; do not route from the display label. |
| Support webhook | The test webhook sends a no-customer-data integration event. The ticket webhook path currently includes organization display data from session state. | Keep the safe test event. Real event dispatch/retry must resolve an approved tenant destination and event from trusted tenant-owned records, not session state or request fields. |

## Security conclusions

1. The current ticket update helper already verifies exactly one returned row and
   checks the requested status values. That does not prevent cross-tenant
   modification because its query is keyed only by ticket ID.
2. The current ticket and audit-log list helpers use a server-side credential
   without tenant filters. This is a high-priority isolation blocker because
   server/service credentials can bypass RLS.
3. Existing ticket and log rows do not contain independently trusted tenant
   ownership. Do not backfill ownership from `organization_name` or
   `company_name`.
4. Gmail and webhook delivery are integration paths, not proof of tenant-safe
   routing. Keep the current single-inbox behavior until a reviewed tenant
   event/destination model exists.
5. Existing verified single-tenant functionality and security controls must
   remain intact while designing the replacement.

## Safe next steps

- Keep this work on `security/tenant-isolation-implementation` and PR #20 Draft.
- Complete the server-side identity-to-membership bridge design and confirm the
  actual Supabase private-schema lookup mechanism before app wiring.
- Separately review the ownership migration and approved ticket/log write path.
- Implement a single tenant-scoped adapter only after those prerequisites are
  approved; require trusted context before network calls.
- Add staging integration tests for known shared ticket IDs, list/read/update,
  log isolation, and tenant-specific notification destinations.
- Preserve anon INSERT-only ticket permissions. Do not add anon SELECT,
  UPDATE, or DELETE.
- Do not merge, deploy, execute SQL, change Supabase policies/secrets, or claim
  multi-tenant readiness based on these synthetic tests or this audit.

This is a code-review record, not a live Supabase test. No customer data or
production configuration was accessed or changed.
