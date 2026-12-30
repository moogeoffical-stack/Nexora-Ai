# Membership lookup adapter contract — resolver alignment

Date: 2026-12-30
Status: design-only contract clarification. No implementation, SQL, or production change.

## Finding

The current fail-closed resolver in `tenant_access.py` validates each membership row against:
- `issuer` equal to the configured trusted issuer;
- `subject` equal to the verified OIDC subject;
- `company_id` as a valid UUID;
- `enabled` exactly `True`;
- `role` in the fixed allowlist.

The server-only RPC proposal intentionally returns a minimal result and does not return issuer or subject. It should also return only active membership rows. Passing the raw RPC response directly into the existing resolver would therefore fail closed because required fields are absent. That is safe, but it would not be a functioning integration.

## Required adapter normalization boundary

The future server-side lookup adapter must be the only component allowed to translate the RPC response into the resolver's row contract.

Inputs to the adapter:
- issuer and subject arguments supplied by the identity bridge after its OIDC claim validation;
- the exact expected issuer configuration;
- a server-only HTTP transport and credential configuration.

RPC response contract:
- JSON array only;
- each row contains exactly the documented minimum fields, initially `company_id` and `role` (plus `membership_id` only if a real downstream need is established);
- RPC guarantees it returns only active memberships for the exact issuer + subject mapping;
- no email, Auth UUID, issuer, subject, raw token, or unrelated profile data is returned.

Adapter behavior:
1. Re-check issuer equals the configured expected issuer and subject is a non-empty exact string before any network request.
2. Call only the fixed RPC path; never accept a caller-supplied schema, function name, table, user UUID, or arbitrary filters.
3. Require a successful HTTP response and a JSON list; reject objects, strings, null, malformed rows, unknown fields, duplicate company IDs, invalid UUIDs, and unknown roles.
4. For each validated RPC row, create a fresh internal mapping with:
   - `issuer`: the exact issuer argument used for this request;
   - `subject`: the exact subject argument used for this request;
   - `company_id`: the validated RPC company UUID;
   - `role`: the validated allowlisted role;
   - `enabled`: `True`, but only because the RPC contract guarantees it filters to active memberships.
5. Pass only these normalized internal rows to `resolve_tenant_context_with_lookup`.
6. Never cache rows across issuer/subject pairs. If any cache is later introduced, it must be keyed by exact issuer + subject, tenant context must be revalidated on every use, and revocation semantics must be explicitly tested. Initial implementation should not cache.
7. On timeout, non-2xx response, malformed payload, duplicate rows, unknown role, or any exception, raise a generic fail-closed lookup error. Do not return partial results.
8. Do not log issuer/subject together with personal data, credentials, API keys, or tokens. Redact request diagnostics.

## Important trust condition

Setting internal `enabled=True` is not a client-side guess. It is valid only after staging proves the database function itself filters to active membership records and the calling server role cannot bypass that function to enumerate underlying tables. If the database cannot prove this, the adapter must not normalize the response or issue a tenant context.

Likewise, the adapter must not fabricate identity claims from the response. The issuer and subject are carried forward from the exact verified arguments that the bridge supplied.

## Required contract tests before integration

Use synthetic data and a mocked transport:
- valid one-row and multi-row responses normalize to the resolver's exact row shape;
- empty list returns no memberships and resolver denies;
- invalid issuer or blank/malformed subject causes zero HTTP calls;
- non-2xx, timeout, JSON decode failure, object response, null response, non-dict row all deny;
- missing/extra fields, invalid company UUID, duplicate company ID, unknown role all deny;
- the RPC URL is fixed and cannot be overridden by caller input;
- normalized issuer and subject equal the exact lookup arguments, not values from the response;
- different identities never share cached membership results (prefer no cache);
- selected company outside the returned set is denied by the existing resolver.

## Scope

This is a contract clarification only. It does not implement the RPC, choose its production owner/grants, prove Supabase privileges, or authorize SQL/app changes. The adapter remains unwired from `app.py`. Continue only after a separate staging project proves the database and PostgREST contract end to end.
