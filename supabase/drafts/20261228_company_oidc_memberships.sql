-- DRAFT ONLY — do not run in production without separate review and approval.
-- Purpose: map an exact, already-validated OIDC issuer+subject to a Supabase
-- Auth user UUID. Company and role remain authoritative in public.company_members.
-- This is proposal material only; no production schema or policy is changed.

begin;

create schema if not exists private;

revoke all on schema private from public;
revoke all on schema private from anon, authenticated;
grant usage on schema private to service_role;

create table private.company_oidc_memberships (
    id uuid primary key default gen_random_uuid(),
    issuer text not null check (length(btrim(issuer)) > 0),
    subject text not null check (length(btrim(subject)) > 0),
    user_id uuid not null references auth.users(id) on delete restrict,
    enabled boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint company_oidc_memberships_issuer_subject_unique
        unique (issuer, subject)
);

-- No client-facing access. The server-side service role may read identity
-- links. It must still join public.company_members by user_id and return
-- every active company membership for explicit selection when there are many.
alter table private.company_oidc_memberships enable row level security;
revoke all on table private.company_oidc_memberships from public, anon, authenticated;
grant select on table private.company_oidc_memberships to service_role;

commit;

-- REQUIRED LOOKUP SEMANTICS (design only; no RPC is created here):
-- 1. Match the exact validated issuer + subject in this private table.
-- 2. Require enabled = true.
-- 3. Join public.company_members cm ON cm.user_id = mapping.user_id.
-- 4. Return every matching row with issuer, subject, cm.company_id, cm.role,
--    and mapping.enabled. Do not use a client-supplied company ID or role.
-- 5. The application must reject zero memberships, duplicate identity links,
--    disabled links, malformed rows, and all lookup errors. If multiple
--    company_members rows exist, require an explicit selected company ID and
--    match it to exactly one returned membership row. Derive role from that row.
--
-- BEFORE ANY EXECUTION OR ADAPTER WIRING:
-- - Verify public.company_members.user_id is UUID and references auth.users(id).
-- - Verify exact company_id and role column names/types and membership semantics.
-- - Verify auth.users(id) FK behavior, schema/table grants, default privileges,
--   RLS, and the server-only access route in the target Supabase project.
-- - Provision user_id only after independently verifying the OIDC identity is
--   linked to that Supabase Auth user. Never infer the link from email equality.
-- - Keep private unexposed; do not grant anon/authenticated access.
-- - Preserve existing ticket anon INSERT-only permissions; do not change them.
-- - This mapping alone does NOT provide ticket/log tenant isolation.
