"""Fail-closed notification dispatch contract builders.

This module does not send email/webhooks or load database records. Callers
must fetch event and destination through a trusted server-side adapter using
the resolver-issued TenantContext before invoking this pure validation layer.
"""
from collections.abc import Mapping
import re
from typing import Any

from tenant_access import TenantAccessDenied, TenantContext, require_role


ALLOWED_CHANNELS = frozenset({"email", "webhook"})
ALLOWED_EVENT_TYPES = frozenset({
    "ticket.created",
    "ticket.status_changed",
})


def build_tenant_notification_dispatch(
    context: TenantContext,
    *,
    event: Mapping[str, Any],
    destination: Mapping[str, Any],
) -> dict[str, str]:
    """Validate tenant ownership and build a minimal server-side dispatch plan.

    The event and destination must already have been loaded by trusted
    server-side queries scoped to context.company_id. This function checks
    their returned ownership again, rejects caller-controlled routing fields,
    and returns only identifiers plus a secret reference. It never returns
    a recipient, webhook URL, credential, or customer payload and performs
    no network or database operation.
    """
    require_role(context, "owner", "admin", "agent")
    if not isinstance(event, Mapping) or not isinstance(destination, Mapping):
        raise TenantAccessDenied("Notification event and destination must be trusted records.")

    company_id = context.company_id
    if event.get("company_id") != company_id:
        raise TenantAccessDenied("Notification event belongs to another tenant.")
    if destination.get("company_id") != company_id:
        raise TenantAccessDenied("Notification destination belongs to another tenant.")

    event_id = event.get("event_id")
    event_type = event.get("event_type")
    idempotency_key = event.get("idempotency_key")
    destination_id = destination.get("destination_id")
    channel = destination.get("channel")
    secret_ref = destination.get("secret_ref")

    if not isinstance(event_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", event_id):
        raise TenantAccessDenied("Notification event ID is invalid.")
    if not isinstance(event_type, str) or event_type not in ALLOWED_EVENT_TYPES:
        raise TenantAccessDenied("Notification event type is not allowed.")
    if not isinstance(idempotency_key, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,128}", idempotency_key
    ):
        raise TenantAccessDenied("Notification idempotency key is invalid.")
    if not isinstance(destination_id, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,128}", destination_id
    ):
        raise TenantAccessDenied("Notification destination ID is invalid.")
    if not isinstance(channel, str) or channel not in ALLOWED_CHANNELS:
        raise TenantAccessDenied("Notification channel is not allowed.")
    if destination.get("enabled") is not True:
        raise TenantAccessDenied("Notification destination is disabled.")
    secret_prefix = f"nexora/tenants/{company_id}/"
    secret_suffix = secret_ref[len(secret_prefix):] if isinstance(secret_ref, str) and secret_ref.startswith(secret_prefix) else ""
    secret_segments = secret_suffix.split("/") if secret_suffix else []
    if (
        not secret_segments
        or any(segment in {".", ".."} for segment in secret_segments)
        or not re.fullmatch(
            r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+){0,4}", secret_suffix
        )
    ):
        raise TenantAccessDenied(
            "A tenant-scoped server-side secret reference is required."
        )

    allowed_types = destination.get("allowed_event_types")
    if (
        not isinstance(allowed_types, (list, tuple, set, frozenset))
        or event_type not in allowed_types
    ):
        raise TenantAccessDenied("Destination is not approved for this event type.")

    return {
        "company_id": company_id,
        "event_id": event_id,
        "event_type": event_type,
        "idempotency_key": idempotency_key,
        "destination_id": destination_id,
        "channel": channel,
        "secret_ref": secret_ref,
    }
