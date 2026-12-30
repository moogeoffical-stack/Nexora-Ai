# Application data-access tenant-isolation inventory

Date: 2026-12-30
Branch: `security/tenant-isolation-implementation`
Scope: static review of the current `app.py` data-access paths. This document records blockers; it does not authorize production changes.

## Summary

The tenant identity resolver and tenant-scoped PostgREST adapter remain isolated groundwork and are not wired into `app.py`. The existing application data-access functions still use the legacy single-organization model. In particular, several read/update paths do not constrain requests by a trusted `company_id`. A display name such as `organization_name` or `company_name` is not a security boundary and cannot substitute for a database tenant identifier.

Do not claim tenant isolation or enable employee/multi-company access until each path below is migrated to a resolver-issued tenant context and backed by independently verified database ownership/RLS or an approved server-only access design.

## Observed paths in `app.py`

| Function | Current behavior observed | Tenant-isolation blocker |
|---|---|---|
| `save_ticket_to_cloud` | POSTs to `nexora_tickets` with the public Supabase key; payload has no `company_id`. | The existing INSERT-only anon path is intentionally retained, but it does not establish tenant ownership in the payload. Do not broaden anon permissions to compensate. |
| `update_ticket_delivery` | PATCH filter uses `ticket_id` only; request uses configured server-side read headers. | No trusted `company_id` filter is sent. A ticket identifier alone is not proof of tenant authorization. |
| `load_cloud_tickets` | GET selects ticket fields and orders/limits results; no `company_id` filter is sent. | The query is not tenant-scoped at the application layer. |
| `save_interaction` | POSTs to `nexora_logs` with the public Supabase key; payload includes display `company_name`, but no `company_id`. | A caller-controlled/display company name is not a tenant ownership key. |
| `load_cloud_audit_logs` | GET selects audit fields and orders/limits results; no `company_id` filter is sent. | The query is not tenant-scoped at the application layer. |

The source currently documents these functions around lines 865, 1012, 1060, 1294, and 1339 respectively; line numbers may move as the branch changes.

## Safe remediation sequence

1. Resolve the live membership provisioning blocker first. The observed `members_insert` policy has NULL `WITH CHECK`; do not use it as a trusted onboarding path.
2. Independently reconcile the effective database grants and RLS state before choosing a server-only PostgREST route. Prior metadata showed an unexpected lack of table privileges for `service_role`; do not assume a secret key has the required access.
3. Establish a reviewed mapping from exact OIDC `issuer + subject` to active membership rows. Never infer membership from email, a display name, or a selected company ID.
4. Migrate each ticket/log insert, read, and status-update path to require a resolver-issued tenant context. Inject `company_id` from that context; never accept it from the browser, form, AI, or caller payload.
5. Require both a tenant filter in each read/update request and response validation that every returned row belongs to the active tenant. Updates must confirm exactly one matching row.
6. Treat notification delivery and status updates as tenant-owned workflows too; verify the ticket-to-company relationship before sending or recording any notification.
7. Add mocked cross-tenant regression tests for every migrated path. Do not run production SQL, alter RLS/grants/secrets, or deploy as part of this documentation-only checkpoint.

## Explicit non-changes

- No changes to `main`.
- No production SQL or Supabase policy/grant/secret changes.
- No changes to the existing anon INSERT-only ticket permission.
- No wiring of tenant identity resolution or the isolated adapter into `app.py`.
- No claim that Nexora is multi-tenant ready.

## Review conclusion

The current single-organization application paths must not be represented as tenant-isolated. The safe next implementation step depends on resolving the membership provisioning policy and confirming a valid server-side database authorization route. Until then, keep the tenant adapter isolated and fail closed.
