# Membership lookup adapter contract — resolver alignment

Date: 2026-12-30
Status: implementation-groundwork contract; staging and production integration are not approved.

## Finding

The current fail-closed resolver in `tenant_access.py` validates each membership row against:
- `issuer` equal to the configured trusted issuer;
- `subject` equal to the verified OIDC subject;
- `company_id` as a valid UUID;
- `enabled` exactly `True`;
- `role` in the fixed allowlist.

The server-only RPC proposal intentionally returns a minimal result and does not return issuer or subject. It should also return only active membership rows. Passing the raw RPC response directly into the existing resolver would therefore fail closed because required fields are absent.

## Required adapter normalization boundary

The server-side lookup adapter is the only component allowed to translate the RPC response into the resolver's row contract.

Inputs:
- issuer and subject supplied by the identity bridge after OIDC claim validation;
- exact expected issuer configuration;
- an explicitly approved fixed RPC path from trusted server configuration;
- server-only HTTP transport and credential configuration.

**No production RPC name, function, endpoint, schema, or SQL is selected by this implementation.** The adapter requires an RPC path at construction and validates its PostgREST RPC path shape. The deployment value must come from a separately reviewed staging contract; it must not come from user input, request parameters, tenant data, or a guess. Tests use a clearly synthetic placeholder path only.

RPC response contract:
- JSON array only;
- each row contains exactly `company_id` and `role` (plus `membership_id` only if a real downstream need is established);
- RPC guarantees it returns only active memberships for the exact issuer + subject mapping;
- no email, Auth UUID, issuer, subject, raw token, or unrelated profile data is returned.

Adapter behavior:
1. Re-check issuer equals configured expected issuer and subject is a non-empty exact string before any network request.
2. Use only the fixed path supplied at trusted construction; never accept a caller-supplied schema, function name, table, user UUID, or arbitrary filters.
3. Require successful HTTP response and JSON list; reject objects, strings, null, malformed rows, unknown fields, duplicate company IDs, invalid UUIDs, and unknown roles.
4. Normalize each validated RPC row using the exact issuer and subject arguments, validated company UUID, allowlisted role, and `enabled=True` only because the RPC contract guarantees active-only results.
5. Pass only normalized internal rows to `resolve_tenant_context_with_lookup`.
6. Do not cache rows across issuer/subject pairs.
7. On timeout, non-2xx response, malformed payload, duplicate rows, unknown role, or exception, fail closed without partial results.
8. Do not log issuer/subject with personal data, credentials, API keys, or tokens.

## Important trust condition

Setting internal `enabled=True` is valid only after staging proves the database function filters active memberships and the calling server role cannot bypass the function to enumerate underlying tables. If this cannot be proven, do not normalize the response or issue a tenant context.

## Required contract tests

Synthetic mocked tests cover valid one-row and multi-row responses, empty results, invalid identity before HTTP, non-2xx/timeout/JSON errors, malformed response shapes, missing/extra fields, invalid UUID, duplicate company, unknown role, fixed configured path, credential shape, no cache, and resolver integration.

## Scope and deployment gates

This is isolated adapter groundwork only. It does not implement the database RPC, choose its owner/grants, prove Supabase privileges, or authorize SQL/app changes. The adapter remains unwired from `app.py`. Continue only after a separate staging project establishes and approves the exact RPC contract, role/grants, ownership, active-membership filtering, and PostgREST access path end to end.
