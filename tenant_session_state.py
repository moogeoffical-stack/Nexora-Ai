"""Explicit cleanup primitives for tenant-owned Streamlit session state.

This module is deliberately not wired into app.py. Callers must first resolve
fresh trusted identity and membership, then clear the old tenant's state before
rendering or loading any data for the newly selected tenant.

Authentication/provider-owned keys are intentionally not included here.
"""
from typing import MutableMapping, Any


TENANT_SESSION_KEYS = frozenset({
    # Organization display/configuration and prompt context
    "company_name",
    "company_context",
    "knowledge_base",
    # Conversation and UI state
    "messages",
    "answer_feedback",
    "active_model",
    "show_workspace",
    "scroll_to_latest",
    # Session-local records and counters
    "local_logs",
    "support_tickets",
    "security_events",
    "ebay_searches_count",
    "ticket_attempted",
    # Integration clients, tokens, test results and errors
    "ebay_token_cache",
    "gemini_client",
    "supabase_write_verified",
    "last_supabase_error",
    "last_support_error",
    "database_test_result",
    "gmail_test_result",
    "webhook_test_result",
    # Security and app error state
    "security_self_test_result",
    "last_app_error",
    # Multilingual ticket feedback
    "multilingual_ticket_language",
    "multilingual_ticket_success_label",
    "multilingual_ticket_failure_message",
})


def clear_tenant_session_state(
    state: MutableMapping[str, Any],
) -> tuple[str, ...]:
    """Remove only explicitly enumerated tenant/session-owned keys.

    This function does not authenticate a user, resolve membership, clear
    provider authentication state, or load a new tenant. It is a cleanup
    primitive only. Unknown keys are preserved intentionally.
    """
    if not hasattr(state, "pop"):
        raise TypeError("Session state must be a mutable mapping.")

    removed = []
    for key in sorted(TENANT_SESSION_KEYS):
        if key in state:
            state.pop(key)
            removed.append(key)
    return tuple(removed)
