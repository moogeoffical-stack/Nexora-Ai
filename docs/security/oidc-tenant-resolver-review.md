# OIDC Identity Bridge and Tenant Resolver Review

**Date:** 2026-12-30  
**Branch:** `security/tenant-isolation-implementation`  
**Status:** static code/test review only. No live identity or Supabase lookup was performed.

## Reviewed components

- `nexora_auth.py`: exact configured OIDC issuer comparison and verified-email/allowlist gate.
- `tenant_identity_bridge.py`: Streamlit server-side identity claim validation and injected membership lookup boundary.
- `tenant_access.py`: fail-closed membership resolution and sealed immutable `TenantContext`.
- `tests/test_nexora_auth.py`, `tests/test_tenant_identity_bridge.py`, and `tests/test_tenant_access.py`: synthetic validation and negative-path coverage.

## Positive findings

1. The issuer is compared exactly against server configuration; no whitespace or URL normalization is used.
2. The OIDC subject must be a non-empty exact string. It is not coerced or trimmed.
3. The bridge requires an authenticated Streamlit user, verified email claim, finite numeric `iat`/`exp`, non-expired token, and bounded future-issued clock skew.
4. The owner path applies the explicit allowlist before invoking membership lookup.
5. The employee membership path does not infer company access from email or domain; it calls the injected lookup with exact issuer + subject.
6. A company selection is only a selector. It must match exactly one row returned by the trusted lookup.
7. Multiple memberships require explicit selection. Missing, duplicate, disabled, malformed, unknown-role, invalid-UUID, or lookup-failure cases deny access.
8. The resolver issues a sealed immutable context; direct construction and forged context use are rejected by the role guard.
9. Existing tests include negative cases for untrusted issuer, unverified email, expired/malformed token times, future-issued tokens, multiple memberships, unlisted company selection, duplicate/disabled membership, malformed lookup output, and lookup exceptions.

## Critical missing production component

No concrete OIDC-to-Supabase Auth identity-link and `company_members` lookup adapter exists in the reviewed files. The bridge accepts an injected `membership_lookup` callable, but that callable is not supplied by a verified Supabase implementation and the bridge is not wired into `app.py`.

Therefore the current code does **not** prove:
- that the Google OIDC `issuer + subject` is linked to the intended Supabase Auth user;
- that the Auth user's UUID matches `company_members.user_id`;
- that the actual `company_members` schema, foreign key, role semantics, enabled/revocation model, grants, RLS, and lookup transport support the proposed design;
- that membership lookup works against the actual project or remains inaccessible to browser/client roles.

The private identity-link table and lookup remain design/draft material. No actual mapping is assumed.

## Decision

No code change is justified in the identity bridge solely from this review: the existing pure validation boundary and synthetic negative tests are already extensive. The next implementation step depends on verified Supabase metadata and an approved server-only lookup transport. Adding a guessed adapter or guessed database query now would create false confidence and could weaken the security boundary.

## Evidence required before implementation

An authorized project administrator/reviewer must independently verify:
1. The linked Google provider identity corresponds to the exact validated OIDC issuer + subject.
2. Exactly one intended Supabase Auth user UUID is linked to that provider identity.
3. `company_members.user_id` is actually a UUID FK to `auth.users.id`, and the company/role/revocation fields and constraints are known.
4. A least-privilege server-only query can resolve the identity link and all active memberships without exposing the private schema or granting browser/client access.
5. Duplicate links, disabled links, membership revocation, multiple companies, malformed rows, and lookup outages all fail closed.

Do not share tokens, cookies, API keys, service-role secrets, full identity JSON, email addresses, or raw user UUIDs in screenshots or chat.

## Safety boundary

This review did not modify `app.py`, execute SQL, access customer rows, change Supabase schema/grants/RLS/policies/secrets, change production settings/data, deploy, or touch `main`. PR #20 remains Draft and unmerged. Do not claim multi-tenant readiness or onboard another institution based on these code-level primitives.
