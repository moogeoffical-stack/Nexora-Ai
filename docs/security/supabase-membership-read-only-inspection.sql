-- Nexora AI: READ-ONLY Supabase membership schema inspection
-- Purpose: collect schema metadata needed to design the OIDC -> Auth user -> company_members lookup.
-- Safety: every statement below is SELECT-only. This file contains no DDL, DML, GRANT,
-- REVOKE, policy changes, secret access, or customer-row reads.
-- Run only in the Supabase SQL Editor if/when the project administrator is comfortable.
-- Share result screenshots with sensitive values redacted. These queries do not select user emails,
-- OIDC subjects, tokens, ticket contents, or any application records.

-- 1) Column names, data types, nullability, and defaults for relevant tables.
select
  table_schema,
  table_name,
  ordinal_position,
  column_name,
  data_type,
  udt_name,
  is_nullable,
  column_default
from information_schema.columns
where (table_schema = 'public' and table_name in ('company_members', 'companies'))
   or (table_schema = 'auth' and table_name = 'users')
order by table_schema, table_name, ordinal_position;

-- 2) Primary-key, unique, and foreign-key definitions for membership/company relationships.
select
  tc.table_schema,
  tc.table_name,
  tc.constraint_name,
  tc.constraint_type,
  kcu.column_name,
  ccu.table_schema as referenced_table_schema,
  ccu.table_name as referenced_table_name,
  ccu.column_name as referenced_column_name
from information_schema.table_constraints tc
left join information_schema.key_column_usage kcu
  on tc.constraint_catalog = kcu.constraint_catalog
 and tc.constraint_schema = kcu.constraint_schema
 and tc.constraint_name = kcu.constraint_name
 and tc.table_name = kcu.table_name
left join information_schema.constraint_column_usage ccu
  on tc.constraint_catalog = ccu.constraint_catalog
 and tc.constraint_schema = ccu.constraint_schema
 and tc.constraint_name = ccu.constraint_name
where (tc.table_schema = 'public' and tc.table_name in ('company_members', 'companies'))
   or (tc.table_schema = 'auth' and tc.table_name = 'users')
order by tc.table_schema, tc.table_name, tc.constraint_type, tc.constraint_name, kcu.ordinal_position;

-- 3) RLS enabled/forced flags for relevant public tables.
select
  n.nspname as schema_name,
  c.relname as table_name,
  c.relrowsecurity as rls_enabled,
  c.relforcerowsecurity as rls_forced
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relname in ('company_members', 'companies', 'nexora_tickets', 'nexora_logs')
  and c.relkind in ('r', 'p')
order by c.relname;

-- 4) Existing RLS policy metadata. This lists policy definitions, not table rows.
select
  schemaname,
  tablename,
  policyname,
  permissive,
  roles,
  cmd,
  qual,
  with_check
from pg_policies
where schemaname = 'public'
  and tablename in ('company_members', 'companies', 'nexora_tickets', 'nexora_logs')
order by tablename, policyname;

-- 5) Explicit table privileges visible through information_schema.
select
  table_schema,
  table_name,
  grantee,
  privilege_type,
  is_grantable
from information_schema.table_privileges
where (table_schema = 'public' and table_name in ('company_members', 'companies', 'nexora_tickets', 'nexora_logs'))
   or (table_schema = 'auth' and table_name = 'users')
order by table_schema, table_name, grantee, privilege_type;

-- 6) Effective schema USAGE/CREATE checks for the current SQL Editor role.
-- has_schema_privilege avoids relying on a non-standard information_schema view.
select
  schema_name,
  has_schema_privilege(current_user, schema_name, 'USAGE') as current_role_has_usage,
  has_schema_privilege(current_user, schema_name, 'CREATE') as current_role_has_create
from (values ('private'), ('public'), ('auth')) as schemas(schema_name)
order by schema_name;

-- Interpretation notes:
-- * A visible column name does not prove a foreign key; use result set 2.
-- * A membership row's role values/active semantics are not inferred by this metadata report.
--   Confirm allowed role values and any enabled/disabled column from result set 1 and constraints.
-- * Information-schema privilege views can be filtered by the SQL Editor role. They are not
--   a complete substitute for a reviewed effective-privilege audit.
-- * The schema privilege check reports only the current SQL Editor role, not anon/authenticated/service_role.
-- * Do not expose the private schema through the Data API as a shortcut.
-- * Do not run any migration or change grants/RLS based only on these results.
