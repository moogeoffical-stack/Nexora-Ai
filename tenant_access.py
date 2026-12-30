"""Fail-closed tenant membership primitives for Nexora AI.

This module is intentionally not wired into app.py yet. Production activation
requires a reviewed private membership table, trusted server-side lookup,
and a verified identity bridge. Never pass user-supplied membership rows here.
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping
from uuid import UUID


ALLOWED_ROLES = frozenset({"owner", "admin", "agent"})
_CONTEXT_SEAL = object()


class TenantAccessDenied(PermissionError):
    """Raised when a trusted tenant membership cannot be proven."""


@dataclass(frozen=True, slots=True, init=False)
class TenantContext:
    """Immutable context that can only be created by the resolver."""

    company_id: str
    role: str
    issuer: str
    subject: str
    _seal: object = field(repr=False, compare=False)

    def __init__(self, *, company_id: str, role: str, issuer: str,
                 subject: str, _seal: object = None) -> None:
        if _seal is not _CONTEXT_SEAL:
            raise TenantAccessDenied(
                "Tenant contexts must be created by the trusted resolver."
            )
        object.__setattr__(self, "company_id", company_id)
        object.__setattr__(self, "role", role)
        object.__setattr__(self, "issuer", issuer)
        object.__setattr__(self, "subject", subject)
        object.__setattr__(self, "_seal", _CONTEXT_SEAL)


def _required_identity_string(value: Any) -> str:
    """Accept an exact, non-empty identity string; never normalize OIDC claims."""
    if not isinstance(value, str) or not value or value != value.strip():
        return ""
    return value


def _non_empty_string(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def resolve_tenant_context(
    *,
    issuer: Any,
    subject: Any,
    expected_issuer: Any,
    membership_rows: Iterable[Mapping[str, Any]],
    selected_company_id: Any = None,
) -> TenantContext:
    """Resolve one enabled membership, validating any selected company.

    A user may have memberships in several companies. If more than one enabled
    membership exists, the caller must supply a selected company ID. That ID
    is only a selector: access is granted only if the trusted lookup returned
    a matching membership for this exact issuer and subject.
    """
    actual_issuer = _required_identity_string(issuer)
    actual_subject = _required_identity_string(subject)
    trusted_issuer = _required_identity_string(expected_issuer)

    if not actual_issuer or not actual_subject or not trusted_issuer:
        raise TenantAccessDenied("Missing or malformed OIDC identity or configured issuer.")
    if actual_issuer != trusted_issuer:
        raise TenantAccessDenied("Unexpected OIDC issuer.")

    matches = []
    try:
        for row in membership_rows:
            if not isinstance(row, Mapping):
                raise TypeError("Membership lookup returned a malformed row.")
            if row.get("issuer") == trusted_issuer and row.get("subject") == actual_subject:
                matches.append(row)
    except Exception as exc:
        raise TenantAccessDenied("Membership lookup failed or is invalid.") from exc

    if not matches:
        raise TenantAccessDenied("No tenant membership exists.")

    if selected_company_id is None:
        if len(matches) != 1:
            raise TenantAccessDenied("A company selection is required.")
        selected = matches
    else:
        requested_company_id = _non_empty_string(selected_company_id)
        try:
            requested_company_id = str(UUID(requested_company_id))
        except (ValueError, AttributeError, TypeError) as exc:
            raise TenantAccessDenied("The selected company ID is invalid.") from exc
        selected = [
            row for row in matches
            if _non_empty_string(row.get("company_id")) == requested_company_id
        ]
        if len(selected) != 1:
            raise TenantAccessDenied("The selected company is not an enabled unique membership.")

    row = selected[0]
    if row.get("enabled") is not True:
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
        company_id=company_id, role=role, issuer=trusted_issuer,
        subject=actual_subject, _seal=_CONTEXT_SEAL,
    )


def require_role(context: TenantContext, *allowed_roles: str) -> None:
    """Raise unless the resolver-created context has an allowed role."""
    if not isinstance(context, TenantContext):
        raise TenantAccessDenied("A trusted tenant context is required.")
    try:
        normalized = {str(role).strip().casefold() for role in allowed_roles}
        if context._seal is not _CONTEXT_SEAL:
            raise TenantAccessDenied("Tenant context was not issued by the trusted resolver.")
        context_company_id = str(UUID(context.company_id))
    except (ValueError, AttributeError, TypeError, TenantAccessDenied) as exc:
        raise TenantAccessDenied("Tenant context is invalid.") from exc
    if (
        not context.issuer or not context.subject
        or context.role not in ALLOWED_ROLES
        or not normalized or context.role not in normalized
        or not context_company_id
    ):
        raise TenantAccessDenied("This role or tenant context is not permitted.")


def resolve_tenant_context_with_lookup(
    *,
    issuer: Any,
    subject: Any,
    expected_issuer: Any,
    membership_lookup: Callable[[str, str], Iterable[Mapping[str, Any]]],
    selected_company_id: Any = None,
) -> TenantContext:
    """Resolve via an injected trusted lookup; fail closed on errors."""
    actual_issuer = _required_identity_string(issuer)
    actual_subject = _required_identity_string(subject)
    trusted_issuer = _required_identity_string(expected_issuer)
    if not actual_issuer or not actual_subject or not trusted_issuer:
        raise TenantAccessDenied("Missing or malformed OIDC identity or configured issuer.")
    if actual_issuer != trusted_issuer:
        raise TenantAccessDenied("Unexpected OIDC issuer.")
    if not callable(membership_lookup):
        raise TenantAccessDenied("A trusted server-side membership lookup is required.")
    try:
        rows = membership_lookup(trusted_issuer, actual_subject)
        if rows is None or isinstance(rows, (str, bytes, Mapping)):
            raise TypeError("Membership lookup returned an invalid result.")
        iterator = iter(rows)
    except Exception as exc:
        raise TenantAccessDenied("Membership lookup failed or is invalid.") from exc
    return resolve_tenant_context(
        issuer=actual_issuer, subject=actual_subject,
        expected_issuer=trusted_issuer, membership_rows=iterator,
        selected_company_id=selected_company_id,
    )
