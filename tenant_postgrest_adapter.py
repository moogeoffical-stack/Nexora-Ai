"""Server-side PostgREST adapter methods requiring a resolver-issued tenant context.

This adapter is deliberately not wired into app.py. It is safe groundwork only:
the live tables must first gain independently verified company_id ownership,
and the trusted OIDC membership lookup must be approved and connected.
"""
from collections.abc import Callable, Mapping
from typing import Any

from tenant_access import TenantAccessDenied, TenantContext
from tenant_data_access import (
    tenant_audit_log_list_filter_params,
    tenant_insert_payload,
    tenant_log_insert_payload,
    tenant_ticket_list_filter_params,
    tenant_ticket_status_update_filter_params,
    tenant_ticket_status_update_payload,
)


class TenantAdapterError(RuntimeError):
    """Raised when a tenant-scoped PostgREST operation cannot be verified."""


class TenantPostgrestAdapter:
    """Narrow ticket/log adapter; credentials and HTTP transport stay server-side."""

    def __init__(
        self,
        *,
        supabase_url: str,
        server_headers: Mapping[str, str],
        request_fn: Callable[..., Any],
    ) -> None:
        if not isinstance(supabase_url, str) or not supabase_url.startswith("https://"):
            raise TenantAdapterError("A valid HTTPS Supabase URL is required.")
        if not isinstance(server_headers, Mapping):
            raise TenantAdapterError("Server-side Supabase headers are required.")
        normalized_headers = {
            str(key).lower(): value for key, value in server_headers.items()
            if isinstance(key, str)
        }
        api_key = normalized_headers.get("apikey")
        authorization = normalized_headers.get("authorization")
        if not isinstance(api_key, str) or not api_key.strip():
            raise TenantAdapterError("A server-side Supabase API key header is required.")

        # Supabase's newer sb_secret_* keys are API keys, not JWTs: send them
        # as apikey only. Legacy service-role JWTs require the same token in
        # both headers. Reject all other/mixed shapes rather than guessing.
        if api_key.startswith("sb_secret_"):
            if authorization is not None:
                raise TenantAdapterError(
                    "A Supabase secret API key must not be combined with Authorization."
                )
        elif api_key.startswith("eyJ") and api_key.count(".") == 2:
            expected_bearer = f"Bearer {api_key}"
            if authorization != expected_bearer:
                raise TenantAdapterError(
                    "A legacy service-role JWT must match in apikey and Bearer authorization."
                )
        else:
            raise TenantAdapterError(
                "Unsupported Supabase server credential format; client and unknown keys are rejected."
            )
        if not callable(request_fn):
            raise TenantAdapterError("A trusted HTTP request function is required.")
        self._base_url = supabase_url.rstrip("/")
        self._headers = dict(server_headers)
        self._request = request_fn

    def _get_rows(
        self,
        *,
        table: str,
        params: Mapping[str, Any],
        limit: int,
        expected_company_id: str,
    ) -> list[dict[str, Any]]:
        safe_limit = min(max(int(limit), 1), 200)
        response = self._request(
            "GET",
            f"{self._base_url}/rest/v1/{table}",
            headers={**self._headers, "Accept": "application/json"},
            params={**dict(params), "limit": str(safe_limit)},
            timeout=15,
        )
        if not response.ok:
            raise TenantAdapterError(f"Tenant-scoped {table} read failed ({response.status_code}).")
        rows = response.json()
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise TenantAdapterError(f"Tenant-scoped {table} response was malformed.")
        # Do not rely on the requested PostgREST filter alone. Verify every
        # returned row before exposing it to the application.
        if any(row.get("company_id") != expected_company_id for row in rows):
            raise TenantAdapterError(f"Tenant-scoped {table} returned a row outside the active tenant.")
        return rows

    def create_ticket(self, context: TenantContext, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Insert one ticket with ownership injected from the trusted context.

        This requires a separately reviewed database write path and company_id
        column. It does not use or change the existing anon INSERT-only path.
        """
        body = tenant_insert_payload(context, payload)
        response = self._request(
            "POST",
            f"{self._base_url}/rest/v1/nexora_tickets",
            headers={
                **self._headers,
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            params={"select": "ticket_id,company_id"},
            json=body,
            timeout=15,
        )
        if not response.ok:
            raise TenantAdapterError(f"Tenant-scoped ticket insert failed ({response.status_code}).")
        rows = response.json()
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise TenantAdapterError("Ticket insert did not confirm exactly one row.")
        row = rows[0]
        if row.get("company_id") != context.company_id or row.get("ticket_id") != body.get("ticket_id"):
            raise TenantAdapterError("Ticket insert response did not confirm the active tenant and ticket ID.")
        return row

    def create_audit_log(self, context: TenantContext, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Insert one audit log with trusted ownership; masking remains upstream."""
        body = tenant_log_insert_payload(context, payload)
        response = self._request(
            "POST",
            f"{self._base_url}/rest/v1/nexora_logs",
            headers={
                **self._headers,
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            params={"select": "id,company_id"},
            json=body,
            timeout=15,
        )
        if not response.ok:
            raise TenantAdapterError(f"Tenant-scoped audit-log insert failed ({response.status_code}).")
        rows = response.json()
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise TenantAdapterError("Audit-log insert did not confirm exactly one row.")
        row = rows[0]
        if row.get("company_id") != context.company_id:
            raise TenantAdapterError("Audit-log insert response did not confirm the active tenant.")
        return row

    def list_tickets(self, context: TenantContext, limit: int = 100) -> list[dict[str, Any]]:
        params = tenant_ticket_list_filter_params(context)
        params.update({
            "select": "ticket_id,company_id,created_at,organization_name,priority,customer_issue,delivery_status,email_status",
            "order": "created_at.desc",
        })
        return self._get_rows(
            table="nexora_tickets", params=params, limit=limit,
            expected_company_id=context.company_id,
        )

    def list_audit_logs(self, context: TenantContext, limit: int = 100) -> list[dict[str, Any]]:
        params = tenant_audit_log_list_filter_params(context)
        params.update({
            "select": "id,company_id,company_name,user_query,ai_response,created_at",
            "order": "created_at.desc",
        })
        return self._get_rows(
            table="nexora_logs", params=params, limit=limit,
            expected_company_id=context.company_id,
        )

    def update_ticket_delivery(
        self,
        context: TenantContext,
        *,
        ticket_id: str,
        email_status: str,
        delivery_status: str,
    ) -> dict[str, Any]:
        # Build/validate context-derived tenant filter and the strict update body
        # before invoking the network transport.
        params = tenant_ticket_status_update_filter_params(context, ticket_id=ticket_id)
        params["select"] = "ticket_id,company_id,email_status,delivery_status"
        payload = tenant_ticket_status_update_payload(
            context,
            {"email_status": email_status, "delivery_status": delivery_status},
        )
        response = self._request(
            "PATCH",
            f"{self._base_url}/rest/v1/nexora_tickets",
            headers={
                **self._headers,
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            params=params,
            json=payload,
            timeout=15,
        )
        if not response.ok:
            raise TenantAdapterError(f"Tenant-scoped ticket update failed ({response.status_code}).")
        rows = response.json()
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise TenantAdapterError("Ticket update did not confirm exactly one row.")
        row = rows[0]
        if (
            row.get("ticket_id") != ticket_id
            or row.get("company_id") != context.company_id
            or row.get("email_status") != email_status
            or row.get("delivery_status") != delivery_status
        ):
            raise TenantAdapterError("Ticket update response did not match the tenant and requested values.")
        return row
