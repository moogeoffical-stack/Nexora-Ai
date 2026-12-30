"""Tenant-scoped PostgREST payload and filter builders.

These helpers are groundwork only and are not yet wired into app.py. They
ensure future server-side data operations carry the resolver-issued company
ID, but they do not replace database constraints, RLS, or end-to-end tests.
"""
from collections.abc import Mapping
import re
from typing import Any

from tenant_access import TenantAccessDenied, TenantContext, require_role


TICKET_INSERT_FIELDS = frozenset({
    "ticket_id",
    "created_at",
    "organization_name",
    "priority",
    "customer_issue",
    "delivery_status",
    "email_status",
})
TICKET_STATUS_UPDATE_FIELDS = frozenset({"email_status", "delivery_status"})
TENANT_LOG_INSERT_FIELDS = frozenset({"company_name", "user_query", "ai_response"})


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
    if (
        not isinstance(record_id, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", record_id)
    ):
        raise TenantAccessDenied("The record ID must be a 1-128 character alphanumeric token.")

    return tenant_filter_params(
        context,
        {record_id_field: f"eq.{record_id}"},
    )


def tenant_insert_payload(
    context: TenantContext,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Build an allowlisted ticket insert with ownership from trusted context."""
    if not isinstance(payload, Mapping):
        raise TenantAccessDenied("Tenant insert payload must be a mapping.")

    company_id = _trusted_company_id(context)
    if "company_id" in payload:
        raise TenantAccessDenied("The tenant ID must come only from the trusted context.")
    if any(key not in TICKET_INSERT_FIELDS for key in payload):
        raise TenantAccessDenied("Ticket insert contains a non-allowlisted field.")
    ticket_id = payload.get("ticket_id")
    if (
        not isinstance(ticket_id, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", ticket_id)
    ):
        raise TenantAccessDenied("Ticket insert requires a valid ticket ID.")

    result = dict(payload)
    result["company_id"] = company_id
    return result



def tenant_log_insert_payload(
    context: TenantContext,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Build an allowlisted audit-log insert with trusted tenant ownership.

    The company name remains display metadata only. This helper is groundwork:
    app.py is not wired to it, and the database must first support company_id
    through a separately reviewed migration and trusted write path.
    """
    if not isinstance(payload, Mapping):
        raise TenantAccessDenied("Audit-log insert payload must be a mapping.")

    company_id = _trusted_company_id(context)
    if "company_id" in payload:
        raise TenantAccessDenied("The tenant ID must come only from the trusted context.")
    if set(payload) != TENANT_LOG_INSERT_FIELDS:
        raise TenantAccessDenied("Audit-log insert must contain exactly the allowlisted fields.")
    if any(not isinstance(value, str) for value in payload.values()):
        raise TenantAccessDenied("Audit-log fields must be strings.")

    result = dict(payload)
    result["company_id"] = company_id
    return result



INSTITUTION_SETTINGS_FIELDS = frozenset({
    "institution_name",
    "support_email",
    "support_phone",
    "default_language",
    "policy_text",
})
KNOWLEDGE_DOCUMENT_FIELDS = frozenset({
    "document_id",
    "title",
    "content",
    "content_type",
    "status",
})


def tenant_institution_settings_update_payload(
    context: TenantContext,
    payload: Mapping[str, Any],
) -> dict[str, str]:
    """Build a strict owner/admin settings patch with trusted tenant context.

    Credentials, destinations, ownership, roles, and arbitrary secret fields
    are intentionally excluded. This helper does not persist data.
    """
    _trusted_company_id(context)
    require_role(context, "owner", "admin")
    if not isinstance(payload, Mapping) or not payload:
        raise TenantAccessDenied("Institution settings must be a non-empty mapping.")
    if any(key not in INSTITUTION_SETTINGS_FIELDS for key in payload):
        raise TenantAccessDenied("Institution settings contain a non-allowlisted field.")
    if any(
        not isinstance(value, str) or not value.strip() or len(value) > 5000
        for value in payload.values()
    ):
        raise TenantAccessDenied("Institution setting values must be non-empty strings up to 5000 characters.")
    for field_name, maximum in (
        ("institution_name", 160),
        ("support_email", 254),
        ("support_phone", 40),
        ("default_language", 32),
    ):
        value = payload.get(field_name)
        if value is not None and len(value) > maximum:
            raise TenantAccessDenied(f"{field_name} exceeds its allowed length.")
    return dict(payload)


def tenant_knowledge_document_insert_payload(
    context: TenantContext,
    payload: Mapping[str, Any],
) -> dict[str, str]:
    """Build an owner/admin-only Knowledge Base insert with trusted ownership."""
    _trusted_company_id(context)
    require_role(context, "owner", "admin")
    if not isinstance(payload, Mapping):
        raise TenantAccessDenied("Knowledge Base document must be a mapping.")
    if "company_id" in payload:
        raise TenantAccessDenied("The tenant ID must come only from the trusted context.")
    if set(payload) != KNOWLEDGE_DOCUMENT_FIELDS:
        raise TenantAccessDenied("Knowledge Base document must contain exactly the allowlisted fields.")
    if any(not isinstance(value, str) or not value.strip() for value in payload.values()):
        raise TenantAccessDenied("Knowledge Base document fields must be non-empty strings.")
    if len(payload["document_id"]) > 128 or not re.fullmatch(r"[A-Za-z0-9_-]+", payload["document_id"]):
        raise TenantAccessDenied("Knowledge Base document ID is invalid.")
    if len(payload["title"]) > 200 or len(payload["content"]) > 50000:
        raise TenantAccessDenied("Knowledge Base title or content exceeds its allowed length.")
    if payload["content_type"] not in {"text/plain", "text/markdown"}:
        raise TenantAccessDenied("Knowledge Base content type is not allowed.")
    if payload["status"] not in {"draft", "published"}:
        raise TenantAccessDenied("Knowledge Base status is not allowed.")
    result = dict(payload)
    result["company_id"] = _trusted_company_id(context)
    return result


def tenant_published_knowledge_filter_params(
    context: TenantContext,
    filters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a tenant filter that always restricts normal retrieval to published documents."""
    if filters is None:
        filters = {}
    if not isinstance(filters, Mapping) or set(filters) - {"document_id"}:
        raise TenantAccessDenied("Knowledge Base filters allow only a document ID.")
    if not filters:
        result = tenant_filter_params(context)
    else:
        raw_id = filters.get("document_id")
        if not isinstance(raw_id, str) or not raw_id.startswith("eq."):
            raise TenantAccessDenied("Knowledge Base document ID filter is invalid.")
        result = tenant_record_filter_params(
            context,
            record_id_field="document_id",
            record_id=raw_id[3:],
        )
    result["status"] = "eq.published"
    return result


def tenant_institution_settings_filter_params(
    context: TenantContext,
) -> dict[str, Any]:
    """Build tenant-only settings lookup filters; settings are one row per company."""
    return tenant_filter_params(context)


def tenant_ticket_list_filter_params(
    context: TenantContext,
) -> dict[str, Any]:
    """Build a safe tenant-only ticket list filter for server-side reads."""
    return tenant_filter_params(context)


def tenant_audit_log_list_filter_params(
    context: TenantContext,
) -> dict[str, Any]:
    """Build a safe tenant-only audit-log list filter for server-side reads."""
    return tenant_filter_params(context)


def tenant_knowledge_document_read_filter_params(
    context: TenantContext,
    *,
    document_id: str,
) -> dict[str, Any]:
    """Agents may read only published documents; owners/admins may inspect drafts."""
    # Validate the resolver-issued context before reading any role attribute.
    _trusted_company_id(context)
    if context.role in {"owner", "admin"}:
        return tenant_record_filter_params(
            context, record_id_field="document_id", record_id=document_id
        )
    if context.role == "agent":
        params = tenant_record_filter_params(
            context, record_id_field="document_id", record_id=document_id
        )
        params["status"] = "eq.published"
        return params
    raise TenantAccessDenied("This role cannot read Knowledge Base documents.")


def tenant_knowledge_document_manage_filter_params(
    context: TenantContext,
    *,
    document_id: str,
) -> dict[str, Any]:
    """Only owners/admins may update or delete a document, always within their tenant."""
    require_role(context, "owner", "admin")
    return tenant_record_filter_params(
        context, record_id_field="document_id", record_id=document_id
    )

def tenant_ticket_status_update_filter_params(
    context: TenantContext,
    *,
    ticket_id: str,
) -> dict[str, Any]:
    """Build the mandatory tenant+ticket filter for a status update."""
    return tenant_record_filter_params(
        context, record_id_field="ticket_id", record_id=ticket_id
    )


def tenant_ticket_status_update_payload(
    context: TenantContext,
    payload: Mapping[str, Any],
) -> dict[str, str]:
    """Build a narrowly allowlisted ticket status update for a trusted tenant.

    Only email_status and delivery_status may be changed through this helper.
    Record IDs and company ownership belong in the separately built tenant
    filter, never in the update body.
    """
    _trusted_company_id(context)
    if not isinstance(payload, Mapping) or not payload:
        raise TenantAccessDenied("Ticket status updates must be a non-empty mapping.")
    if any(key not in TICKET_STATUS_UPDATE_FIELDS for key in payload):
        raise TenantAccessDenied("Ticket status update contains a non-allowlisted field.")
    if any(
        not isinstance(value, str) or not value.strip() or len(value) > 160
        for value in payload.values()
    ):
        raise TenantAccessDenied("Ticket status values must be non-empty strings of at most 160 characters.")
    return dict(payload)
