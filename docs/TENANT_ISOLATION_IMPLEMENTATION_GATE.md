# Nexora AI tenant isolation — implementation gate

## Branch safety
This work is isolated on `security/tenant-isolation-implementation`, based on `main`. Do not merge to `main` or deploy until all gates below pass.

## Confirmed blocker
The current Streamlit Google OIDC identity (`iss`, `sub`, verified email) is not proven to be the same identity as Supabase Auth `auth.uid()`. The existing Supabase membership row belongs to a Supabase Auth user ID. Email similarity is not a safe identity link.

## Required identity decision
Choose and verify exactly one supported bridge before writing authorization code:
1. Authenticate the user through Supabase Auth using a supported OIDC provider flow, so database policies receive the corresponding authenticated JWT and `auth.uid()`; or
2. Keep Streamlit OIDC and create a private server-only mapping from the exact verified OIDC issuer+subject to a company membership. This mapping must be administered only by a trusted owner/bootstrap process, never self-created by a logged-in user. All lookups stay server-side; no mapping table read access for anon/authenticated clients.

Do not use email/domain as the tenant key. Do not ask users to paste OIDC subjects or secrets into chat.

## Database changes — draft only
After the identity bridge and membership lifecycle are approved:
- Add nullable `company_id` foreign keys and indexes to `nexora_tickets` and `nexora_logs`.
- Backfill legacy rows only from verified ownership/provenance; do not infer ownership from editable organization names.
- Deploy application writes with a trusted company ID, and scope every read/update by it.
- Verify counts and ownership before considering NOT NULL.
- Keep anon ticket/log access INSERT-only; do not add public SELECT/UPDATE/DELETE.
- Repair the `company_members` INSERT policy so users cannot self-enroll or assign privileged roles.
- Enable `companies` RLS only together with validated policies and working application paths.

No SQL in this document is approved for production execution.

## Application enforcement checklist
- Resolve one active company membership from the verified identity on every session.
- Treat organization/company labels as display-only, never authorization inputs.
- Include tenant ID on ticket and log writes.
- Filter ticket reads, log reads, and ticket status updates by tenant ID.
- Reject missing membership and cross-tenant record access.
- Keep service-role credentials server-side only; remember they bypass RLS.
- Ensure exports, settings, knowledge bases, alerts, and webhooks are tenant-scoped before onboarding other organizations.

## Release gates
Use two synthetic companies and two separate test identities:
- A can read/update only A data.
- B can read/update only B data.
- A cannot read or update B records even with a known ticket ID.
- Unauthenticated and no-membership users are denied.
- Users cannot self-enroll or promote themselves.
- Existing Nexora login, ticket persistence, alerts, webhook, and security tests still pass.
- Confirm no secrets, real customer records, or banking data are committed to Git.

## Current status
- A fail-closed Streamlit OIDC-to-tenant bridge helper exists in `tenant_identity_bridge.py`.
- Unit coverage exists in `tests/test_tenant_identity_bridge.py` for trusted membership, wrong issuer, unverified/unapproved identity, logged-out user, missing/duplicate/disabled membership, lookup failure, and missing adapter.
- The bridge is intentionally not wired into `app.py`; no trusted database lookup adapter is available or verified.
- The detailed adapter and activation contract is documented in `docs/TENANT_IDENTITY_BRIDGE_INTEGRATION.md`.
- CI passed for the bridge and test commits on the feature branch.
- No production code path, Supabase policy/schema/grant, secret, or deployment has been changed by this branch. PR #20 remains Draft.