-- DRAFT ONLY — do not run in production without a separate review and approval.
-- Purpose: map an exact, already-validated OIDC issuer+subject to one company role.
-- This file is a proposal, not an applied migration. It deliberately does not
-- alter existing ticket/log tables, RLS policies, or company_members.

begin;

create schema if not exists private;

revoke all on schema private from public;
revoke all on schema private from anon, authenticated;
grant usage on schema private to service_role;

create table private.company_oidc_memberships (
    id uuid primary key default gen_random_uuid(),
    issuer text not null check (length(btrim(issuer)) > 0),
    subject text not null check (length(btrim(subject)) > 0),
    company_id uuid not null references public.companies(id) on delete restrict,
    role text not null check (role in ('owner', 'admin', 'agent')),
    enabled boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint company_oidc_memberships_issuer_subject_unique
        unique (issuer, subject)
);

-- No client-facing access. The server-side service role may read mappings;
-- it must still validate the OIDC identity and fail closed in application code.
alter table private.company_oidc_memberships enable row level security;
revoke all on table private.company_oidc_memberships from public, anon, authenticated;
grant select on table private.company_oidc_memberships to service_role;

commit;

-- Operational requirements before any application wiring:
-- 1. Provision rows only through a separately controlled owner/bootstrap process.
-- 2. Never accept issuer, subject, company_id, role, or enabled from browser input.
-- 3. Use the exact issuer from a validated Google OIDC token; do not infer it.
-- 4. Confirm private schema access method in the target Supabase project. If
--    PostgREST cannot query this private schema, build and review a server-only
--    database function/connection path before app integration.
-- 5. Add tests for duplicate, missing, disabled, unknown, and cross-company users.
-- 6. This table alone does NOT provide ticket/log tenant isolation.
