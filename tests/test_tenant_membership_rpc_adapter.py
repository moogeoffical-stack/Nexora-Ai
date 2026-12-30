"""Synthetic network-mocked tests for the configured membership RPC adapter."""
import unittest

from tenant_access import TenantAccessDenied, resolve_tenant_context_with_lookup
from tenant_membership_rpc_adapter import MembershipLookupError, TenantMembershipRpcAdapter

ISSUER = "https://accounts.google.com"
SUBJECT = "synthetic-google-subject"
COMPANY_A = "dc183534-36d8-46dc-bca8-48a3707ece4f"
COMPANY_B = "6d7c54df-68d1-4e95-b11f-2a29ac3c00f7"
# Test-only placeholder. This is not a proposed or deployed RPC name.
TEST_RPC_PATH = "/rest/v1/rpc/synthetic_membership_lookup"


class FakeResponse:
    def __init__(self, payload, ok=True):
        self.payload, self.ok = payload, ok
    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class Transport:
    def __init__(self, response=None):
        self.response = response or FakeResponse([])
        self.calls = []
    def __call__(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.response


def make_adapter(transport, **kwargs):
    return TenantMembershipRpcAdapter(
        supabase_url="https://synthetic.supabase.co",
        expected_issuer=ISSUER,
        rpc_path=TEST_RPC_PATH,
        server_headers={"apikey": "sb_secret_synthetic"},
        request_fn=transport,
        **kwargs,
    )


class MembershipRpcAdapterTests(unittest.TestCase):
    def test_valid_row_normalizes_only_from_verified_arguments(self):
        transport = Transport(FakeResponse([{"company_id": COMPANY_A, "role": " Agent "}]))
        adapter = make_adapter(transport)
        rows = adapter(ISSUER, SUBJECT)
        self.assertEqual(rows, [{
            "issuer": ISSUER, "subject": SUBJECT, "company_id": COMPANY_A,
            "role": "agent", "enabled": True,
        }])
        method, url, kwargs = transport.calls[0]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith(TEST_RPC_PATH))
        self.assertEqual(kwargs["json"], {"p_issuer": ISSUER, "p_subject": SUBJECT})
        context = resolve_tenant_context_with_lookup(
            issuer=ISSUER, subject=SUBJECT, expected_issuer=ISSUER,
            membership_lookup=adapter,
        )
        self.assertEqual(context.company_id, COMPANY_A)

    def test_multiple_rows_support_explicit_company_selection(self):
        transport = Transport(FakeResponse([
            {"company_id": COMPANY_A, "role": "owner"},
            {"company_id": COMPANY_B, "role": "agent"},
        ]))
        adapter = make_adapter(transport)
        context = resolve_tenant_context_with_lookup(
            issuer=ISSUER, subject=SUBJECT, expected_issuer=ISSUER,
            membership_lookup=adapter, selected_company_id=COMPANY_B,
        )
        self.assertEqual(context.company_id, COMPANY_B)
        self.assertEqual(context.role, "agent")

    def test_empty_list_returns_no_memberships_and_resolver_denies(self):
        adapter = make_adapter(Transport(FakeResponse([])))
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context_with_lookup(
                issuer=ISSUER, subject=SUBJECT, expected_issuer=ISSUER,
                membership_lookup=adapter,
            )

    def test_invalid_identity_causes_no_network_call(self):
        transport = Transport()
        adapter = make_adapter(transport)
        for issuer, subject in (("https://attacker.example", SUBJECT), (ISSUER, ""), (ISSUER, " padded ")):
            with self.subTest(issuer=issuer, subject=subject), self.assertRaises(MembershipLookupError):
                adapter(issuer, subject)
        self.assertEqual(transport.calls, [])

    def test_rejects_non_list_or_malformed_payloads(self):
        for payload in (None, {}, "rows", [None], ["row"]):
            with self.subTest(payload=payload):
                adapter = make_adapter(Transport(FakeResponse(payload)))
                with self.assertRaises(MembershipLookupError):
                    adapter(ISSUER, SUBJECT)

    def test_rejects_missing_or_extra_fields(self):
        for row in (
            {"company_id": COMPANY_A},
            {"company_id": COMPANY_A, "role": "agent", "email": "unexpected"},
            {"company_id": COMPANY_A, "role": "agent", "issuer": ISSUER},
        ):
            with self.subTest(row=row):
                adapter = make_adapter(Transport(FakeResponse([row])))
                with self.assertRaises(MembershipLookupError):
                    adapter(ISSUER, SUBJECT)

    def test_rejects_invalid_company_id_and_duplicate_company(self):
        for rows in (
            [{"company_id": "not-a-uuid", "role": "agent"}],
            [{"company_id": COMPANY_A, "role": "agent"}, {"company_id": COMPANY_A, "role": "owner"}],
        ):
            with self.subTest(rows=rows):
                adapter = make_adapter(Transport(FakeResponse(rows)))
                with self.assertRaises(MembershipLookupError):
                    adapter(ISSUER, SUBJECT)

    def test_rejects_unknown_or_non_string_role(self):
        for role in ("superadmin", "customer", None, 3):
            adapter = make_adapter(Transport(FakeResponse([{"company_id": COMPANY_A, "role": role}])))
            with self.subTest(role=role), self.assertRaises(MembershipLookupError):
                adapter(ISSUER, SUBJECT)

    def test_http_error_timeout_and_json_error_fail_closed(self):
        adapter = make_adapter(Transport(FakeResponse([], ok=False)))
        with self.assertRaises(MembershipLookupError):
            adapter(ISSUER, SUBJECT)
        def timeout(*args, **kwargs):
            raise TimeoutError("synthetic timeout")
        with self.assertRaises(MembershipLookupError):
            make_adapter(timeout)(ISSUER, SUBJECT)
        adapter = make_adapter(Transport(FakeResponse(ValueError("bad json"))))
        with self.assertRaises(MembershipLookupError):
            adapter(ISSUER, SUBJECT)

    def test_rpc_path_is_fixed_after_trusted_construction(self):
        transport = Transport(FakeResponse([]))
        adapter = make_adapter(transport)
        with self.assertRaises(TypeError):
            adapter(ISSUER, SUBJECT, rpc_path="/rest/v1/rpc/other")
        self.assertEqual(transport.calls, [])
        self.assertEqual(transport.calls, [])

    def test_rejects_unapproved_path_shapes_at_construction(self):
        for path in (
            "/rest/v1/rpc/",
            "/rest/v1/rpc/name/extra",
            "https://evil.example/rest/v1/rpc/name",
            "/rest/v1/rpc/name?select=*",
            "/rest/v1/private/name",
        ):
            with self.subTest(path=path), self.assertRaises(MembershipLookupError):
                TenantMembershipRpcAdapter(
                    supabase_url="https://synthetic.supabase.co",
                    expected_issuer=ISSUER, rpc_path=path,
                    server_headers={"apikey": "sb_secret_synthetic"},
                    request_fn=Transport(),
                )

    def test_rejects_client_or_mixed_credentials(self):
        for headers in (
            {"apikey": "sb_publishable_fake"},
            {"apikey": "sb_secret_fake", "Authorization": "Bearer token"},
            {"apikey": "eyJheader.payload.signature", "Authorization": "Bearer wrong.payload.signature"},
        ):
            with self.subTest(headers=headers), self.assertRaises(MembershipLookupError):
                TenantMembershipRpcAdapter(
                    supabase_url="https://synthetic.supabase.co",
                    expected_issuer=ISSUER, rpc_path=TEST_RPC_PATH,
                    server_headers=headers, request_fn=Transport(),
                )

    def test_no_cross_identity_cache(self):
        transport = Transport(FakeResponse([]))
        adapter = make_adapter(transport)
        adapter(ISSUER, SUBJECT)
        adapter(ISSUER, "another-subject")
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(transport.calls[0][2]["json"]["p_subject"], SUBJECT)
        self.assertEqual(transport.calls[1][2]["json"]["p_subject"], "another-subject")


if __name__ == "__main__":
    unittest.main()
