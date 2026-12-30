# Supabase live membership metadata observations — 2026-12-30

**Status: security blocker identified; no production changes made.** This note records redacted, user-shared results from SELECT-only metadata queries run by the project administrator in the Supabase SQL Editor on 2026-12-30. It contains no row UUIDs, credentials, tokens, or customer records.

## Observed schema

The Table Editor showed `public.company_members` with one record. A SELECT-only information-schema query returned these columns:

| Column | Type |
|---|---|
| `id` | `uuid` |
| `company_id` | `uuid` |
| `user_id` | `uuid` |
| `role` | `text` |
| `created_at` | `timestamp with time zone` |

A foreign-key metadata query showed a foreign key for `company_id`. A separate query filtering specifically for `user_id` returned zero rows: no `user_id` foreign key was observed. The pasted result for the `company_id` query did not fully show the referenced table/column, so this note does not infer its target.

## Observed RLS policy catalog

The SELECT-only `pg_policies` query returned four policies, all assigned to `authenticated`:

| Policy | Command | Observed expression |
|---|---|---|
| `members_select` | SELECT | `user_id = auth.uid() OR private.is_company_member(company_id)` |
| `members_insert` | INSERT | `qual = NULL`; `with_check = NULL` |
| `members_update` | UPDATE | `private.is_company_owner(company_id) AND role <> 'owner'` |
| `members_delete` | DELETE | `private.is_company_owner(company_id) AND role <> 'owner'` |

**Critical interpretation:** the `members_insert` policy is permissive and has neither a `USING` expression nor a `WITH CHECK` expression in the observed catalog. PostgreSQL treats an omitted INSERT check as true. The separate privilege query reported `authenticated` has table-level INSERT privilege. Therefore, if this policy is active for the table, the RLS policy itself does not constrain which `user_id` / `company_id` pair an authenticated caller may insert (beyond table constraints and any other controls not yet evidenced). This is a high-priority membership-escalation risk and a **no-go** for multi-tenant onboarding.

The table's `relrowsecurity` / `relforcerowsecurity` flags were not separately inspected. If RLS is not enabled, policies do not provide protection; that would not make the table safe. Do not treat the policy catalog alone as proof of effective runtime enforcement.

## Observed helper functions and EXECUTE grants

Two functions were returned from the private schema:

- `private.is_company_member(uuid)`: SQL, STABLE, SECURITY DEFINER, empty search path; checks `public.company_members` for matching `company_id` and `user_id = auth.uid()`.
- `private.is_company_owner(uuid)`: SQL, STABLE, SECURITY DEFINER, empty search path; checks `public.companies` for matching company ID and `owner_user_id = auth.uid()`.

The privilege query showed `EXECUTE` for `authenticated` and `postgres` on each function, `is_grantable = false`, and no PUBLIC grant row. Function definitions and these grants are useful evidence, but do not by themselves prove the whole authorization model is safe.

## Observed table privileges and triggers

The `has_table_privilege` query returned:

| Role | SELECT | INSERT | UPDATE | DELETE |
|---|---:|---:|---:|---:|
| `anon` | false | false | false | false |
| `authenticated` | true | true | true | true |
| `service_role` | false | false | false | false |

The `service_role` result is unexpected and must be reconciled against the actual project role/grant configuration before choosing a server-only lookup transport. Do not assume service-role access based on its name.

The information-schema trigger query returned zero rows for `public.company_members`. This only establishes that the query found no visible triggers; it is not a substitute for a complete database privilege or event-trigger audit.

A constraints query returned five rows, but the shared output did not include the row details. No conclusions about primary keys, uniqueness, or check constraints are recorded here.

## Security decision and required action

1. **Do not onboard tenants or wire the live employee membership flow.**
2. Do not attempt to repair this by granting more client permissions, exposing the `private` schema, or using email-based identity matching.
3. The `members_insert` policy requires an explicit least-privilege design and independent review. A future policy must bind insertion to an authorized provisioning path; ordinary authenticated users must not be able to self-assign arbitrary users or companies.
4. Review effective RLS enablement/force flags, all policy definitions, table/column grants, default privileges, constraints, and role inheritance with an authorized administrator.
5. Reconcile the unexpected `service_role` privilege result before designing a server-only OIDC lookup. Keep identity-link storage private and use a narrowly scoped server-only transport.
6. Verify the exact Google OIDC issuer + subject to Supabase Auth user mapping through a trusted administrative process. Do not equate OIDC `sub` with `auth.users.id` or infer the link from email.
7. Any production policy/grant/schema correction requires a separately reviewed change plan and explicit approval. No corrective SQL is included in this document.

## Scope and safety

Only SELECT-only metadata queries were executed for this inspection. No INSERT, UPDATE, DELETE, DDL, migration, policy/grant change, secret change, deployment, or production record change was made. Preserve the existing anon ticket INSERT-only boundary. PR #20 remains Draft and unmerged.
