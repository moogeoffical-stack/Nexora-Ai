"""Tenant-scoped PostgREST payload and filter builders.

These helpers are groundwork only and are not yet wired into app.py. They
ensure future server-side data operations carry the resolver-issued company
ID, but they do not replace database constraints, RLS, or end-to-end tests.
"""
from collections.abc import Mapping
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


def tenant_insert_payload(
    context: TenantContext,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Copy an insert payload and attach the trusted, immutable tenant ID."""
    if not isinstance(payload, Mapping):
        raise TenantAccessDenied("Tenant insert payload must be a mapping.")

    company_id = _trusted_company_id(context)
    supplied_company_id = payload.get("company_id")
    if supplied_company_id is not None and supplied_company_id != company_id:
        raise TenantAccessDenied("A caller cannot assign a record to another tenant.")

    result = dict(payload)
    result["company_id"] = company_id
    return result
