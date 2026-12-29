"""Tenant-scoped PostgREST payload and filter builders.

These helpers are groundwork only and are not yet wired into app.py. They
ensure future server-side data operations carry the resolver-issued company
ID, but they do not replace database constraints, RLS, or end-to-end tests.
"""
from collections.abc import Mapping
import re
from typing import Any

from tenant_access import TenantAccessDenied, TenantContext, require_role


def _trusted_company_id(context: TenantContext) -> str:
    """Return the company ID only from a valid resolver-issued context."""
    require_role(context, "owner", "admin", "agent")
    return context.company_id


def tenant_filter_params(
    context: TenantContext,
    filters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build PostgREST filters that always include the trusted company ID.

    Callers may add record IDs or other business filters, but may not provide
    or override company_id. For an update, include the record ID here too.
    """
    if filters is None:
        filters = {}
    if not isinstance(filters, Mapping):
        raise TenantAccessDenied("Tenant filters must be a mapping.")
    if "company_id" in filters:
        raise TenantAccessDenied("The tenant filter cannot be supplied by a caller.")

    result = dict(filters)
    result["company_id"] = f"eq.{_trusted_company_id(context)}"
    return result


def tenant_record_filter_params(
    context: TenantContext,
    *,
    record_id_field: str,
    record_id: str,
) -> dict[str, Any]:
    """Build a single-record filter that cannot omit the trusted tenant ID.

    Use this for ticket updates/lookups by a known record identifier. The
    field name is restricted to a simple database identifier; the record ID
    must be a non-empty string. This helper does not execute a database call.
    """
    if (
        not isinstance(record_id_field, str)
        or not re.fullmatch(r"[a-z][a-z0-9_]*", record_id_field)
        or record_id_field == "company_id"
    ):
        raise TenantAccessDenied("The record ID field is invalid.")
    if not isinstance(record_id, str) or not record_id.strip():
        raise TenantAccessDenied("The record ID must be a non-empty string.")

    return tenant_filter_params(
        context,
        {record_id_field: f"eq.{record_id}"},
    )


def tenant_insert_payload(
    context: TenantContext,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Copy an insert payload and attach the trusted, immutable tenant ID."""
    if not isinstance(payload, Mapping):
        raise TenantAccessDenied("Tenant insert payload must be a mapping.")

    company_id = _trusted_company_id(context)
    if "company_id" in payload:
        raise TenantAccessDenied("The tenant ID must come only from the trusted context.")

    result = dict(payload)
    result["company_id"] = company_id
    return result
