# OIDC → Supabase Auth → Company Membership Verification Checklist

**Status: evidence-gathering only.** This checklist does not authorize SQL writes, schema changes, grants, RLS changes, secret changes, deployment, or production data migration.

## Purpose

Before implementing a membership lookup, prove the identity chain without guessing:

`validated Google OIDC issuer + subject`
→ exactly one verified Supabase Auth user
→ `public.company_members.user_id`
→ trusted `company_id + role` membership rows.

The Google OIDC `sub` is not assumed to equal the Supabase Auth user UUID. Email equality, email domain, display name, organization label, and UI/session state are not identity proof.

## Evidence to collect

### A. Supabase Auth identity relationship

An authorized project administrator should inspect the intended owner account in Supabase Auth and verify:

- The Auth user exists and is enabled/usable.
- Google is present as a linked identity/provider for that Auth user.
- The provider identity corresponds to the same Google account used by the server-validated Streamlit OIDC session.
- The relationship is unambiguous: one intended Auth user, no duplicate or conflicting Google identity association.
- The Auth user's UUID is the value referenced by the membership table's `user_id` column.

Do not paste access tokens, refresh tokens, ID tokens, cookies, API keys, service-role keys, full identity JSON, or personal email addresses into chat, logs, screenshots, or the repository. If evidence is shared for review, redact actual user UUIDs and emails; show only provider name, field names, relationship outcome, and whether the match was independently verified.

If the Auth provider identity cannot be verified against the exact server-side OIDC issuer + subject, stop. Do not create a mapping based only on matching email addresses.

### B. Membership schema

Run only the existing SELECT-only inspection script:

`docs/security/supabase-membership-read-only-inspection.sql`

Review the returned metadata for:

- `public.company_members.user_id` data type and nullability.
- A real foreign-key constraint from `company_members.user_id` to `auth.users.id`.
- `company_members.company_id` data type and its actual referenced company key, if a foreign key exists.
- `role` data type, constraints, and allowed values.
- Whether membership has an enabled/disabled field or another documented revocation mechanism.
- Whether multiple company membership rows per Auth user are permitted by the actual constraints.

Metadata output must not be interpreted as proof of row ownership or an existing owner membership. Do not query or share customer records for this verification.

### C. Lookup transport and database controls

Before choosing an adapter, the project administrator and reviewer must establish:

- The exact server-only lookup transport (for example, a narrowly scoped server-side database connection or a reviewed server-only RPC).
- The lookup can read the private identity-link table without exposing the `private` schema through the Data API.
- Only the intended server execution role can perform the lookup; browser/client roles cannot read identity links or invoke it.
- Effective grants, default privileges, RLS behavior, and function execution permissions have been reviewed for the actual project.
- The lookup accepts only validated issuer and subject from the server-side auth session, performs exact matching, joins to `company_members`, and returns only the minimum required fields.
- Timeouts, duplicate links, disabled links, malformed results, missing memberships, and database errors all deny access.

The current SQL inspection script is metadata-only. Information-schema privilege views may be filtered by the SQL Editor role and do not constitute a complete effective-privilege audit.

## Required outcomes before implementation

| Check | Required result | If not proven |
|---|---|---|
| OIDC identity | Exact issuer + subject from validated server session | Stop; do not map by email |
| Auth link | One independently verified Google identity linked to one Auth user | Stop; no guessed UUID |
| Membership FK | Actual `user_id` UUID relationship to `auth.users.id` | Stop; do not assume |
| Company relation | Actual company key and relationship verified | Stop; do not invent tenant IDs |
| Role/revocation | Allowed roles and active/revoked semantics documented | Stop; deny by default |
| Lookup route | Server-only and least-privilege, private schema stays unexposed | Stop; do not expose schema |
| Isolation tests | Staging tenant A/B negative tests pass | Do not enable multi-tenant paths |

## Provisioning and lifecycle controls

Only an authorized administrator may provision or revoke an identity link after independently verifying the identity relationship. The eventual process must support:

- Explicit approval and audit trail for initial linking.
- Disable/revoke without deleting historical audit evidence.
- Safe company membership addition/removal and role changes.
- Account recovery and identity-provider relinking.
- Duplicate/conflict detection and review.
- No user self-enrollment and no automatic mapping from email/domain.

No actual mapping values are included in this document. The draft migration under `supabase/drafts/` remains review material and must not be run until schema and transport are verified and separate approval is obtained.

## Current project checkpoint

As of this checklist's addition:

- The tenant resolver and adapters are code-level groundwork, not connected to live `app.py` paths.
- No real Supabase OIDC-to-Auth mapping has been verified or implemented.
- No Supabase SQL has been run for this work.
- No schema, grants, RLS, policies, secrets, production records, deployment, or `main` changes are authorized by this document.
- PR #20 must remain Draft and unmerged pending review and separate explicit approval.
