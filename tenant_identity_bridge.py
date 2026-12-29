"""Bridge a validated Streamlit OIDC identity to a trusted tenant membership.

This module is deliberately adapter-driven: the lookup must be supplied by a
reviewed server-only database adapter. It never accepts tenant IDs or
membership rows from browser/session input and fails closed on every error.
"""
from typing import Any, Callable, Iterable, Mapping

from nexora_auth import is_allowed_identity, is_trusted_oidc_issuer
from tenant_access import TenantContext, TenantAccessDenied, resolve_tenant_context_with_lookup


def resolve_streamlit_tenant(
    *,
    user: Any,
    allowed_emails: object,
    expected_issuer: object,
    membership_lookup: Callable[[str, str], Iterable[Mapping[str, Any]]],
) -> TenantContext:
    """Resolve a tenant from authenticated Streamlit OIDC claims.

    Call only with Streamlit's server-side st.user object. The caller must
    still enforce the normal Nexora sign-in gate before rendering the app.
    A server-only lookup adapter is mandatory; no fallback tenant is allowed.
    """
    if user is None or getattr(user, "is_logged_in", False) is not True:
        raise TenantAccessDenied("An authenticated identity is required.")

    issuer = getattr(user, "iss", None)
    subject = getattr(user, "sub", None)
    email = getattr(user, "email", None)
    email_verified = getattr(user, "email_verified", None)

    if not is_trusted_oidc_issuer(issuer, expected_issuer):
        raise TenantAccessDenied("The OIDC issuer is missing or not trusted.")

    if not is_allowed_identity(
        email=email,
        email_verified=email_verified,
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
