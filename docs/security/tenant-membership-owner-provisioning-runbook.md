# Tenant membership owner-provisioning runbook

**Status: design/runbook draft only.** This document does not create memberships, grant access, execute SQL, change Supabase settings, or authorize production onboarding.

## Purpose

Define how a company owner or Nexora administrator may request, approve, disable, transfer, and recover a company membership after the identity bridge and trusted lookup have been implemented and reviewed.

## Non-negotiable rules

- A membership is keyed by the exact validated OIDC `issuer` + `subject`; the company ID and role are selected only by an authorized provisioning operator.
- Never authorize by email address, email domain, display name, organization label, browser input, URL parameter, chat message, or Streamlit session state.
- Never accept `issuer`, `subject`, `company_id`, `role`, or `enabled` from the user being onboarded.
- No self-enrollment and no automatic tenant creation from first login.
- Require exactly one enabled OIDC-to-Supabase-Auth identity link. A linked user may have multiple company memberships; each selected company must match exactly one enabled `company_members` row. Missing, duplicate, disabled, malformed, or ambiguous per-company membership denies access.
- Provisioning and changes must be auditable without storing ID tokens, access tokens, passwords, or unnecessary personal data.
- Preserve current anonymous ticket INSERT-only permissions. Do not grant client-side membership reads or ticket/log reads/updates.
- A service-role credential remains server-side and does not remove the need for tenant filters on every operation.

## Before provisioning is enabled

The following gates must be completed and separately approved:

1. Pin and verify the deployed Streamlit authentication version and authenticated OIDC issuer/subject claim shape without logging tokens.
2. Confirm the actual Supabase membership storage and server-only lookup mechanism, including exposed schemas, effective grants, and default privileges.
3. Review the identity-link schema and unique constraint on issuer+subject, its `user_id` foreign key, the `company_members` company/role constraints, and disable/revoke semantics.
4. Implement the identity bridge and prove unknown, disabled, duplicate, wrong-issuer, malformed, and lookup-error cases fail closed.
5. Implement tenant-scoped ownership for tickets, logs, settings, knowledge bases, notifications, exports, and background jobs.
6. Pass two-tenant integration tests, known-record-ID negative tests, existing regression tests, and staged concurrency/load tests.
7. Complete security review and obtain explicit approval for any production SQL, RLS/policy, secret, or deployment change.

Until these gates pass, use this document as a planning checklist only. Do not onboard real companies through the proposed flow.

## New membership request

1. Receive a request from a verified company representative through an approved administrative channel.
2. Verify the company's legal/operational identity and the requester's authority outside the application. Record the verification reference, not sensitive identity documents in application logs.
3. Confirm the target company record already exists and obtain its immutable company UUID from the trusted administrative source.
4. Confirm the user's identity through the approved OIDC sign-in process. The application must obtain the exact issuer and subject from the validated server-side identity session; the user must not type or submit these values.
5. Have a separate authorized operator approve the requested role. Use least privilege: agent by default; admin only when necessary; owner reserved for formally designated owners.
6. Check that no membership already exists for the exact issuer+subject. A duplicate or conflicting mapping must stop the process and be investigated, not overwritten automatically.
7. Provision the mapping through the reviewed server-only administrative mechanism.
8. Verify the resulting row is unique, enabled, tied to the approved company UUID, and assigned the approved role.
9. Verify login resolves only that company. Use synthetic test records to prove a second tenant cannot be selected or read.
10. Record the operator, approver, timestamp, change reference, company UUID, and role in a protected audit trail. Do not record tokens or secrets.

## Role changes

- Require an authorized approver and a documented reason.
- Apply least privilege and avoid role escalation based only on a user's request.
- Revoke existing sessions or require re-authentication where the final implementation supports it.
- Verify the new role is reflected by a fresh server-side membership lookup.
- Test that the former role's prohibited operations are denied.

## Disable or revoke access

- Disable the exact membership through the reviewed administrative mechanism; do not delete audit evidence.
- Treat lookup errors or uncertainty as denial, not temporary access.
- Verify the user is denied on the next authorization check and cannot use stale cached membership.
- Review active sessions, background jobs, pending alerts, and any support access that may have been initiated under the membership.
- Preserve the audit record of who disabled access and why.

## Company transfer or identity recovery

- Never change a membership's company UUID based solely on an email change, display name, or support chat.
- Require independent verification by authorized representatives of both the current and receiving company, plus an authorized Nexora approver.
- Prefer disabling the old mapping and creating a separately approved new mapping rather than silently reassigning ownership.
- Review ownership of existing tickets, logs, settings, knowledge bases, exports, and pending notifications before any transfer. Historical ownership must never be inferred from editable company labels.
- For lost-account recovery, verify control through the approved identity provider and an independent administrative process. Do not bypass OIDC validation or use email-only recovery.

## Incident response

If a membership is suspected to be misassigned or compromised:

1. Disable the affected mapping through the approved administrative path.
2. Preserve relevant security audit evidence while excluding tokens and secrets.
3. Review access decisions and tenant-scoped operations for the affected identity and company.
4. Check alerts, webhooks, exports, caches, and background jobs for cross-tenant exposure.
5. Rotate affected credentials only through the separately approved secrets process.
6. Re-enable access only after identity, company ownership, and authorization have been independently re-verified.

## Current implementation boundary

The current PR contains resolver primitives and synthetic unit tests, but no live membership lookup, owner-provisioning UI, administrative endpoint, or production database integration. The current app ticket/log paths remain unscoped as recorded in the tenant-scope audits. This runbook does not change that status and does not establish multi-tenant readiness.


## Live Supabase blocker update — 2026-12-30

SELECT-only metadata inspection of the target project found an `authenticated` INSERT policy on `public.company_members` with both `qual` and `with_check` NULL, while `authenticated` also has table-level INSERT privilege. No trigger was returned. Effective RLS flags, inherited grants, column grants, default privileges, and the complete constraint definitions have not yet been established.

**Provisioning is disabled by design until this is resolved.** Do not onboard tenants or wire the employee membership flow. Ordinary authenticated users must not be able to create arbitrary `user_id` / `company_id` / `role` combinations. Review `docs/security/membership-insert-policy-risk-and-remediation-design.md` before designing any correction. This is a design blocker only; no production SQL or policy/grant change is authorized.

The privilege query also unexpectedly reported no table privileges for `service_role`; do not assume it is a working server-only PostgREST lookup route until effective grants are independently reconciled.
