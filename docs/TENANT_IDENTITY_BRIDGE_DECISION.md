# Nexora AI identity bridge — decision record

## Status
Design only. This record does not authorize production changes, SQL execution, Supabase policy changes, or deployment.

## Current facts
- The Streamlit gate accepts a logged-in Google identity only when its email is verified and on the explicit server-side allowlist.
- The gate currently reads `email`, `email_verified`, and `sub`; it does not validate or compare the OIDC issuer (`iss`).
- The tenant resolver requires an exact issuer + subject pair and a single enabled membership row. It is not wired to the app or database.
- Existing `company_members.user_id` represents a Supabase Auth user UUID. A Google OIDC `sub` is not interchangeable with `auth.uid()`.
- Existing tickets and logs do not have a trusted `company_id`.

## Safe bridge direction
For the current Streamlit-native Google sign-in architecture, the candidate bridge is a server-only membership lookup keyed by the exact validated OIDC `iss` + `sub`. Membership rows must be provisioned by an owner-controlled process. The browser, session state, organization name, email domain, and user-supplied IDs must never create or select a tenant membership.

This is a candidate architecture, not yet an implementation decision. Before wiring it:
1. Verify the deployed Streamlit version and documented claim interface exposes the validated issuer claim reliably.
2. Verify the exact Google issuer value from the authenticated claim; do not infer it from email or provider branding.
3. Verify a private-schema lookup path in the actual Supabase project. Do not assume PostgREST exposes the private schema.
4. If private-schema access is not supported, design a narrowly scoped server-only database function or trusted database connection and review its privileges.
5. Define owner provisioning, disable/revoke, transfer, and recovery procedures.

## Authorization invariants
- Exactly one active membership must match (issuer, subject); zero or multiple matches deny access.
- The tenant ID and role come only from the trusted membership record.
- The issuer must equal a server-configured expected issuer and the subject must come from the validated login session.
- No authorization by email equality, email domain, display company name, URL parameter, form field, or session-supplied company ID.
- Service-role credentials remain server-side; every operation must still use the resolved tenant ID.
- No public SELECT/UPDATE/DELETE policy is introduced for tickets or logs.

## Application rollout order
1. Complete and test the issuer/subject identity bridge in isolation.
2. Review and approve a schema migration adding tenant ownership to tickets and logs. Legacy ownership must be proven, never guessed from organization labels.
3. Update ticket/log inserts, reads, and ticket status updates to require the resolved tenant context.
4. Make institution settings and knowledge bases tenant-owned.
5. Scope exports, Gmail alerts, and webhook events to the resolved tenant.
6. Test two synthetic tenants and prove cross-tenant reads/updates fail, including attempts with known record IDs.
7. Re-run existing regression tests and review the complete diff before any production approval.

## Explicitly out of scope
- No merge to `main`.
- No production SQL or schema migration.
- No Supabase RLS or policy changes.
- No Secrets or credential changes.
- No multi-tenant readiness claim until end-to-end isolation is proven.
