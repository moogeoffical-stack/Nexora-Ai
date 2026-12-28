"""Fail-closed tenant membership primitives for Nexora AI.

This module is intentionally not wired into app.py yet. Production activation
requires a reviewed private membership table, trusted server-side lookup,
and a verified identity bridge. Never pass user-supplied membership rows here.
"""
from dataclasses import dataclass
from typing import Any, Iterable, Mapping
from uuid import UUID


ALLOWED_ROLES = frozenset({"owner", "admin", "agent"})


class TenantAccessDenied(PermissionError):
    """Raised when a trusted tenant membership cannot be proven."""


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Immutable authorization context created only from a trusted mapping."""

    company_id: str
    role: str
    issuer: str
    subject: str


def _non_empty_string(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def resolve_tenant_context(
    *,
    issuer: Any,
    subject: Any,
    expected_issuer: Any,
    membership_rows: Iterable[Mapping[str, Any]],
) -> TenantContext:
    """Resolve exactly one enabled membership for a verified OIDC identity.

    The caller MUST obtain membership_rows through a server-only trusted
    database path after validating the OIDC token. This function does not
    validate tokens, query the database, or accept a tenant ID from a user.
    """
    actual_issuer = _non_empty_string(issuer)
    actual_subject = _non_empty_string(subject)
    trusted_issuer = _non_empty_string(expected_issuer)

    if not actual_issuer or not actual_subject or not trusted_issuer:
        raise TenantAccessDenied("Missing OIDC identity or configured issuer.")
    if actual_issuer != trusted_issuer:
        raise TenantAccessDenied("Unexpected OIDC issuer.")

    matches = []
    try:
        for row in membership_rows:
            if not isinstance(row, Mapping):
                continue
            if (
                row.get("issuer") == trusted_issuer
                and row.get("subject") == actual_subject
            ):
                matches.append(row)
    except TypeError as exc:
        raise TenantAccessDenied("Membership lookup is invalid.") from exc

    if len(matches) != 1:
        raise TenantAccessDenied("No unique tenant membership exists.")

    row = matches[0]
    enabled = row.get("enabled")
    if enabled is not True:
        raise TenantAccessDenied("Tenant membership is disabled.")

    role = _non_empty_string(row.get("role")).casefold()
    if role not in ALLOWED_ROLES:
        raise TenantAccessDenied("Tenant membership has an invalid role.")

    company_id = _non_empty_string(row.get("company_id"))
    try:
        company_id = str(UUID(company_id))
    except (ValueError, AttributeError, TypeError) as exc:
        raise TenantAccessDenied("Tenant membership has an invalid company ID.") from exc

    return TenantContext(
        company_id=company_id,
        role=role,
        issuer=trusted_issuer,
        subject=actual_subject,
    )


def require_role(context: TenantContext, *allowed_roles: str) -> None:
    """Raise unless the immutable context has one of the requested roles."""
    if not isinstance(context, TenantContext):
        raise TenantAccessDenied("A trusted tenant context is required.")
    normalized = {str(role).strip().casefold() for role in allowed_roles}
    if not normalized or context.role not in normalized:
        raise TenantAccessDenied("This role is not permitted to perform the action.")
