"""Bridge a validated Streamlit OIDC identity to a trusted tenant membership.

This module is deliberately adapter-driven: the lookup must be supplied by a
reviewed server-only database adapter. It never accepts tenant IDs or
membership rows from browser/session input and fails closed on every error.
"""
from typing import Any, Callable, Iterable, Mapping

from nexora_auth import is_allowed_identity, is_trusted_oidc_issuer
from tenant_access import TenantContext, TenantAccessDenied, resolve_tenant_context_with_lookup


def _verified_identity_claims(user: Any, expected_issuer: object) -> tuple[str, str]:
    """Validate server-side login, exact issuer/subject, and verified email."""
    if user is None or getattr(user, "is_logged_in", False) is not True:
        raise TenantAccessDenied("An authenticated identity is required.")

    issuer = getattr(user, "iss", None)
    subject = getattr(user, "sub", None)
    email = getattr(user, "email", None)
    email_verified = getattr(user, "email_verified", None)

    if not is_trusted_oidc_issuer(issuer, expected_issuer):
        raise TenantAccessDenied("The OIDC issuer is missing or not trusted.")

    if (
        not isinstance(subject, str)
        or not subject
        or subject != subject.strip()
        or not isinstance(email, str)
        or not email.strip()
        or not (
            email_verified is True
            or (
                isinstance(email_verified, str)
                and email_verified.strip().casefold() == "true"
            )
        )
    ):
        raise TenantAccessDenied("The authenticated identity claims are incomplete or unverified.")

    return issuer, subject


def resolve_streamlit_tenant(
    *,
    user: Any,
    allowed_emails: object,
    expected_issuer: object,
    membership_lookup: Callable[[str, str], Iterable[Mapping[str, Any]]],
) -> TenantContext:
    """Resolve tenant for the existing restricted owner/allowlist sign-in path."""
    issuer, subject = _verified_identity_claims(user, expected_issuer)
    if not is_allowed_identity(
        email=getattr(user, "email", None),
        email_verified=getattr(user, "email_verified", None),
        subject=subject,
        allowed_emails=allowed_emails,
    ):
        raise TenantAccessDenied("The authenticated identity is not approved.")

    return resolve_tenant_context_with_lookup(
        issuer=issuer,
        subject=subject,
        expected_issuer=expected_issuer,
        membership_lookup=membership_lookup,
    )


def resolve_streamlit_member_tenant(
    *,
    user: Any,
    expected_issuer: object,
    membership_lookup: Callable[[str, str], Iterable[Mapping[str, Any]]],
) -> TenantContext:
    """Resolve an ordinary company employee by verified OIDC membership.

    This separate entry point intentionally does not use the deployment-wide
    owner email allowlist. The trusted server-side issuer+subject membership
    lookup is the authorization decision. It is not wired into app.py; do not
    activate it until the app has a separately reviewed authentication flow
    and all tenant-scoped data paths are integrated and tested.
    """
    issuer, subject = _verified_identity_claims(user, expected_issuer)
    return resolve_tenant_context_with_lookup(
        issuer=issuer,
        subject=subject,
        expected_issuer=expected_issuer,
        membership_lookup=membership_lookup,
    )
