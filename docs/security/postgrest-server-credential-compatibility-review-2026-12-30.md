# PostgREST server credential compatibility review — 2026-12-30

**Status: code-review finding; no runtime or production changes made.**

## Finding

The current `app.py` credential setup distinguishes two Supabase key formats:

- A newer `sb_secret_*` key is placed in the `apikey` header only.
- A legacy JWT-shaped service-role key (detected by the `eyJ...` shape) is placed in `apikey` and also in `Authorization: Bearer ...`.

The branch's `TenantPostgrestAdapter.__init__` currently requires both a non-empty `apikey` header and a non-empty Bearer `Authorization` header for every configuration.

Consequently, the adapter rejects the newer secret-key header shape that the current app configuration intentionally supports. This is a compatibility blocker for future integration, even though the adapter is not currently wired into `app.py`.

## Security interpretation

The constructor's header-shape validation does not establish which Supabase role the credential represents, whether it has the required table privileges, or whether RLS is bypassed. A syntactically valid Bearer value is not proof of a service-role identity.

Do not weaken the guard by accepting arbitrary missing Authorization headers. Do not place a `sb_secret_*` key in the Bearer header. Do not log or expose either credential.

The live metadata inspection also reported unexpected `service_role` table privileges (false for SELECT/INSERT/UPDATE/DELETE); this must be reconciled independently before choosing the adapter's execution identity.

## Required resolution before wiring

1. Confirm the exact Supabase key format supported by the deployed project and the official gateway behavior for that key type.
2. Define an explicit, narrow credential-mode contract: either legacy JWT service-role mode with both headers, or newer secret-key mode with `apikey` only. Reject all ambiguous or mixed configurations.
3. Verify the credential's actual server-side role and effective privileges through an authorized, read-only review; never infer role from a header's presence or prefix alone.
4. Keep the credential server-side only and ensure request logging cannot include headers.
5. Add synthetic tests for each supported mode, malformed keys, missing headers, mixed modes, and rejection of client/anon credentials.
6. Preserve tenant filters and returned-row ownership checks independently of credential mode. Credential validity must never substitute for tenant authorization.

## Current decision

Do not wire `TenantPostgrestAdapter` into `app.py` yet. No code behavior, Supabase schema, grants, RLS, secrets, production records, deployment, or `main` branch were changed for this review. PR #20 remains Draft and unmerged.
