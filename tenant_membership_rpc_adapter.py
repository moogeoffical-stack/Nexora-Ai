"""Server-only, fail-closed adapter for an explicitly configured membership RPC.

This module is not wired into app.py. The RPC name/path is intentionally not
invented here: deployment must supply the exact path only after the staging
database contract has been reviewed and approved.
"""
import re
from collections.abc import Callable, Mapping
from typing import Any
from uuid import UUID

from tenant_access import ALLOWED_ROLES, TenantAccessDenied


RPC_FIELDS = frozenset({"company_id", "role"})
_RPC_PATH_PATTERN = re.compile(r"^/rest/v1/rpc/[a-z][a-z0-9_]*$")


class MembershipLookupError(TenantAccessDenied):
    """Raised when the server-only membership lookup cannot be trusted."""


class TenantMembershipRpcAdapter:
    """Configured-path PostgREST RPC adapter; no cache or caller-controlled query."""

    def __init__(
        self,
        *,
        supabase_url: str,
        expected_issuer: str,
        rpc_path: str,
        server_headers: Mapping[str, str],
        request_fn: Callable[..., Any],
    ) -> None:
        if not isinstance(supabase_url, str) or not supabase_url.startswith("https://"):
            raise MembershipLookupError("A valid HTTPS Supabase URL is required.")
        if not isinstance(expected_issuer, str) or not expected_issuer or expected_issuer != expected_issuer.strip():
            raise MembershipLookupError("A fixed trusted OIDC issuer is required.")
        if not isinstance(rpc_path, str) or not _RPC_PATH_PATTERN.fullmatch(rpc_path):
            raise MembershipLookupError("An explicitly approved fixed membership RPC path is required.")
        if not isinstance(server_headers, Mapping):
            raise MembershipLookupError("Server-only Supabase credentials are required.")
        headers = {str(k).lower(): v for k, v in server_headers.items() if isinstance(k, str)}
        api_key = headers.get("apikey")
        authorization = headers.get("authorization")
        if not isinstance(api_key, str) or not api_key.strip():
            raise MembershipLookupError("A server-only Supabase API key is required.")
        if api_key.startswith("sb_secret_"):
            if authorization is not None:
                raise MembershipLookupError("Secret API keys must not be mixed with Authorization.")
        elif api_key.startswith("eyJ") and api_key.count(".") == 2:
            if authorization != f"Bearer {api_key}":
                raise MembershipLookupError("Legacy server JWT headers must match exactly.")
        else:
            raise MembershipLookupError("Unsupported or client Supabase key format.")
        if not callable(request_fn):
            raise MembershipLookupError("A trusted HTTP transport is required.")
        self._base_url = supabase_url.rstrip("/")
        self._expected_issuer = expected_issuer
        self._rpc_path = rpc_path
        self._headers = dict(server_headers)
        self._request = request_fn

    def __call__(self, issuer: str, subject: str) -> list[dict[str, Any]]:
        """Return normalized resolver rows for this exact verified identity."""
        if (
            not isinstance(issuer, str) or issuer != self._expected_issuer
            or not isinstance(subject, str) or not subject or subject != subject.strip()
        ):
            raise MembershipLookupError("The verified OIDC identity is invalid.")
        try:
            response = self._request(
                "POST",
                f"{self._base_url}{self._rpc_path}",
                headers={**self._headers, "Content-Type": "application/json", "Accept": "application/json"},
                json={"p_issuer": issuer, "p_subject": subject},
                timeout=10,
            )
            if not response.ok:
                raise MembershipLookupError("The membership lookup request was denied.")
            payload = response.json()
        except MembershipLookupError:
            raise
        except Exception as exc:
            raise MembershipLookupError("The membership lookup is unavailable.") from exc

        if not isinstance(payload, list):
            raise MembershipLookupError("The membership lookup response is malformed.")

        normalized: list[dict[str, Any]] = []
        seen_companies: set[str] = set()
        for item in payload:
            if not isinstance(item, Mapping) or set(item.keys()) != RPC_FIELDS:
                raise MembershipLookupError("The membership lookup response fields are invalid.")
            company_id = item.get("company_id")
            role = item.get("role")
            if not isinstance(company_id, str):
                raise MembershipLookupError("A membership company ID is invalid.")
            try:
                company_id = str(UUID(company_id))
            except (ValueError, TypeError, AttributeError) as exc:
                raise MembershipLookupError("A membership company ID is invalid.") from exc
            if company_id in seen_companies:
                raise MembershipLookupError("Duplicate company memberships were returned.")
            seen_companies.add(company_id)
            if not isinstance(role, str) or role.strip().casefold() not in ALLOWED_ROLES:
                raise MembershipLookupError("A membership role is invalid.")
            normalized.append({
                "issuer": issuer,
                "subject": subject,
                "company_id": company_id,
                "role": role.strip().casefold(),
                # Trust this only after staging proves the RPC filters active rows.
                "enabled": True,
            })
        return normalized
