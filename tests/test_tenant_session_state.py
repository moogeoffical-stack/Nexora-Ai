"""Tests for explicit tenant-owned Streamlit session cleanup."""
import unittest

from tenant_session_state import TENANT_SESSION_KEYS, clear_tenant_session_state


class ClearTenantSessionStateTests(unittest.TestCase):
    def test_removes_all_explicit_tenant_keys(self):
        state = {key: "synthetic" for key in TENANT_SESSION_KEYS}
        removed = clear_tenant_session_state(state)
        self.assertEqual(set(removed), set(TENANT_SESSION_KEYS))
        self.assertEqual(state, {})

    def test_preserves_authentication_and_unknown_keys(self):
        state = {
            "tenant_context": "old-context",
            "user": "provider-auth-object",
            "oauth2": {"token": "synthetic-provider-state"},
            "custom_unreviewed_key": "keep",
            "company_name": "Tenant A",
            "messages": [{"role": "assistant", "content": "synthetic"}],
        }
        removed = clear_tenant_session_state(state)
        self.assertEqual(set(removed), {"company_name", "messages"})
        self.assertEqual(state["tenant_context"], "old-context")
        self.assertEqual(state["user"], "provider-auth-object")
        self.assertEqual(state["oauth2"], {"token": "synthetic-provider-state"})
        self.assertEqual(state["custom_unreviewed_key"], "keep")

    def test_is_idempotent(self):
        state = {"company_name": "Tenant A", "unrelated": 1}
        first = clear_tenant_session_state(state)
        second = clear_tenant_session_state(state)
        self.assertEqual(first, ("company_name",))
        self.assertEqual(second, ())
        self.assertEqual(state, {"unrelated": 1})

    def test_rejects_non_mutable_mapping(self):
        with self.assertRaises(TypeError):
            clear_tenant_session_state(None)


if __name__ == "__main__":
    unittest.main()
