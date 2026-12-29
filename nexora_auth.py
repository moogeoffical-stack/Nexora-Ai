"""Optional, fail-closed Google OIDC access gate for Nexora AI."""

from collections.abc import Iterable


def is_trusted_oidc_issuer(issuer: object, expected_issuer: object) -> bool:
    """Require the authenticated OIDC issuer to exactly match server config.

    This is a pure validation primitive. The caller must obtain issuer from
    the validated server-side identity session, never from client input.
    """
    return bool(
        isinstance(issuer, str)
        and issuer
        and isinstance(expected_issuer, str)
        and expected_issuer
        and issuer == expected_issuer
    )


def normalize_allowed_emails(values: object) -> set[str]:
    """Return a normalized email allowlist from a list/tuple or comma-separated string."""
    if isinstance(values, str):
        candidates = values.split(",")
    elif isinstance(values, Iterable):
        candidates = values
    else:
        candidates = ()

    return {
        str(value).strip().casefold()
        for value in candidates
        if str(value).strip() and "@" in str(value).strip()
    }


def is_allowed_identity(
    email: object,
    email_verified: object,
    subject: object,
    allowed_emails: object,
) -> bool:
    """Require a verified OIDC identity and an explicit email allowlist match.

    OIDC subject is an opaque identifier: accept only a non-empty string
    exactly as supplied by the authenticated identity provider. Do not coerce
    arbitrary objects to strings or trim/normalize the subject.
    """
    normalized_email = (
        email.strip().casefold()
        if isinstance(email, str)
        else ""
    )
    verified = email_verified is True or (
        isinstance(email_verified, str)
        and email_verified.strip().casefold() == "true"
    )
    stable_subject = (
        subject
        if isinstance(subject, str) and subject and subject == subject.strip()
        else ""
    )
    return bool(
        normalized_email
        and verified
        and stable_subject
        and normalized_email in normalize_allowed_emails(allowed_emails)
    )


def require_nexora_access(st) -> None:
    """
    Enforce Google OIDC when [nexora_auth].enabled is true.

    Authentication remains disabled until the owner adds Google OIDC credentials
    and an explicit allowlist to Streamlit Secrets. When enabled, missing or
    unapproved identity data is denied by default.
    """
    try:
        auth_config = st.secrets.get("nexora_auth", {})
    except Exception:
        auth_config = {}

    if not hasattr(auth_config, "get"):
        auth_config = {}

    if "enabled" not in auth_config:
        return

    enabled_value = auth_config.get("enabled")
    if enabled_value is False or str(enabled_value).strip().casefold() in {
        "false", "0", "no", "off", ""
    }:
        return

    allowed_emails = normalize_allowed_emails(auth_config.get("allowed_emails", []))
    if not allowed_emails:
        st.error(
            "Nexora access is locked: add at least one approved email to "
            "the server-side [nexora_auth].allowed_emails setting."
        )
        st.stop()

    login = getattr(st, "login", None)
    logout = getattr(st, "logout", None)
    user = getattr(st, "user", None)

    if not callable(login) or user is None:
        st.error(
            "Google sign-in is enabled, but this Streamlit deployment does not "
            "expose the required built-in authentication API. Update and verify "
            "the Streamlit version before enabling access."
        )
        st.stop()

    if not bool(getattr(user, "is_logged_in", False)):
        st.info("Sign in with an approved Google account to continue.")
        if st.button("Continue with Google", type="primary", use_container_width=True):
            try:
                login()
            except Exception:
                st.error(
                    "Google sign-in is not configured correctly. Check the "
                    "server-side [auth] settings and Google redirect URI."
                )
        st.stop()

    # When configured, pin the authenticated server-side OIDC issuer.
    # Leaving expected_issuer unset preserves the existing single-account
    # allowlist mode; tenant membership resolution must not be enabled until
    # this issuer pin and the server-only membership lookup are configured.
    if "expected_issuer" in auth_config and not is_trusted_oidc_issuer(
        getattr(user, "iss", None),
        auth_config.get("expected_issuer"),
    ):
        st.error(
            "Access denied. The authenticated identity provider is not trusted "
            "by this Nexora deployment."
        )
        if callable(logout) and st.button("Sign out"):
            logout()
        st.stop()

    if not is_allowed_identity(
        email=getattr(user, "email", ""),
        email_verified=getattr(user, "email_verified", False),
        subject=getattr(user, "sub", ""),
        allowed_emails=allowed_emails,
    ):
        st.error(
            "Access denied. This Google account is not on Nexora's approved "
            "access list. Contact the Nexora administrator."
        )
        if callable(logout) and st.button("Sign out"):
            logout()
        st.stop()

    # Show the authenticated email only after the verified identity passes the allowlist.
    st.sidebar.caption("Signed in with Google")
    st.sidebar.write(str(getattr(user, "email", "")).strip())

    if callable(logout) and st.sidebar.button("Sign out", key="nexora_sign_out"):
        logout()
        st.stop()
