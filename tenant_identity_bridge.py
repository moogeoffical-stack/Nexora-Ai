"""Bridge a validated Streamlit OIDC identity to a trusted tenant membership.

This module is deliberately adapter-driven: the lookup must be supplied by a
reviewed server-only database adapter. It never accepts tenant IDs or
membership rows from browser/session input and fails closed on every error.
"""
import math
import time
from typing import Any, Callable, Iterable, Mapping

from nexora_auth import is_allowed_identity, is_trusted_oidc_issuer
from tenant_access import TenantContext, TenantAccessDenied, resolve_tenant_context_with_lookup

CLOCK_SKEW_SECONDS = 60


def _is_finite_number(value: Any) -> bool:
    """Check NumericDate values without allowing huge integers to raise."""
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _verified_identity_claims(user: Any, expected_issuer: object, *, now: float | None = None) -> tuple[str, str]:
    """Validate login, exact issuer/subject, verified email, and token times."""
    if user is None or getattr(user, "is_logged_in", False) is not True:
        raise TenantAccessDenied("An authenticated identity is required.")

    issuer = getattr(user, "iss", None)
    subject = getattr(user, "sub", None)
    email = getattr(user, "email", None)
    email_verified = getattr(user, "email_verified", None)
    issued_at = getattr(user, "iat", None)
    expires_at = getattr(user, "exp", None)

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

    # bool is an int subclass in Python, so explicitly reject it.
    if (
        isinstance(issued_at, bool)
        or not isinstance(issued_at, (int, float))
        or not _is_finite_number(issued_at)
        or issued_at < 0
        or isinstance(expires_at, bool)
        or not isinstance(expires_at, (int, float))
        or not _is_finite_number(expires_at)
        or expires_at < 0
    ):
        raise TenantAccessDenied("The OIDC token time claims are missing or malformed.")

    current_time = time.time() if now is None else now
    if (
        not isinstance(current_time, (int, float))
        or isinstance(current_time, bool)
        or not _is_finite_number(current_time)
        or current_time < 0
    ):
        raise TenantAccessDenied("The server clock value is invalid.")
    if expires_at <= current_time:
        raise TenantAccessDenied("The OIDC identity token has expired.")
    if issued_at > current_time + CLOCK_SKEW_SECONDS or expires_at <= issued_at:
        raise TenantAccessDenied("The OIDC token time claims are inconsistent or not yet valid.")

    return issuer, subject


def resolve_streamlit_tenant(
    *,
    user: Any,
    allowed_emails: object,
    expected_issuer: object,
    membership_lookup: Callable[[str, str], Iterable[Mapping[str, Any]]],
    now: float | None = None,
) -> TenantContext:
    """Resolve tenant for the existing restricted owner/allowlist sign-in path."""
    issuer, subject = _verified_identity_claims(user, expected_issuer, now=now)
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
    now: float | None = None,
) -> TenantContext:
    """Resolve an ordinary company employee by verified OIDC membership.

    This separate entry point intentionally does not use the deployment-wide
    owner email allowlist. The trusted server-side issuer+subject membership
    lookup is the authorization decision. It is not wired into app.py; do not
    activate it until the app has a separately reviewed authentication flow
    and all tenant-scoped data paths are integrated and tested.
    """
    issuer, subject = _verified_identity_claims(user, expected_issuer, now=now)
    return resolve_tenant_context_with_lookup(
        issuer=issuer,
        subject=subject,
        expected_issuer=expected_issuer,
        membership_lookup=membership_lookup,
    )
