"""Network-mocked tests for the isolated tenant PostgREST adapter."""
import unittest

from tenant_access import TenantAccessDenied, resolve_tenant_context
from tenant_postgrest_adapter import TenantAdapterError, TenantPostgrestAdapter


ISSUER = "https://accounts.google.com"
COMPANY_A = "dc183534-36d8-46dc-bca8-48a3707ece4f"
COMPANY_B = "6d7c54df-68d1-4e95-b11f-2a29ac3c00f7"
TICKET_ID = "NXR-SYNTHETIC-SHARED"


def make_context(company_id=COMPANY_A, subject="synthetic-user"):
    return resolve_tenant_context(
        issuer=ISSUER,
        subject=subject,
        expected_issuer=ISSUER,
        membership_rows=[{
            "issuer": ISSUER,
            "subject": subject,
            "company_id": company_id,
            "role": "owner",
            "enabled": True,
        }],
    )


class FakeResponse:
    def __init__(self, rows, ok=True, status_code=200):
        self._rows = rows
        self.ok = ok
        self.status_code = status_code

    def json(self):
        return self._rows


class RecordingTransport:
    def __init__(self, response=None):
        self.calls = []
        self.response = response or FakeResponse([])

    def __call__(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.response


class TenantPostgrestAdapterTests(unittest.TestCase):
    def setUp(self):
        self.transport = RecordingTransport()
        self.adapter = TenantPostgrestAdapter(
            supabase_url="https://synthetic-project.supabase.co",
            server_headers={
                "apikey": "eyJsynthetic.payload.signature",
                "Authorization": "Bearer eyJsynthetic.payload.signature",
            },
            request_fn=self.transport,
        )
        self.tenant_a = make_context(COMPANY_A, "synthetic-a")
        self.tenant_b = make_context(COMPANY_B, "synthetic-b")

    def test_ticket_insert_attaches_trusted_company_and_verifies_returned_row(self):
        self.transport.response = FakeResponse([{
            "ticket_id": TICKET_ID,
            "company_id": COMPANY_A,
        }])
        row = self.adapter.create_ticket(self.tenant_a, {
            "ticket_id": TICKET_ID,
            "organization_name": "Synthetic display label",
            "priority": "NORMAL",
            "customer_issue": "Synthetic issue",
            "delivery_status": "Created",
            "email_status": "Pending",
        })
        method, url, kwargs = self.transport.calls[0]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/rest/v1/nexora_tickets"))
        self.assertEqual(kwargs["json"]["company_id"], COMPANY_A)
        self.assertEqual(kwargs["json"]["ticket_id"], TICKET_ID)
        self.assertEqual(row["company_id"], COMPANY_A)

    def test_ticket_insert_rejects_foreign_tenant_response(self):
        self.transport.response = FakeResponse([{
            "ticket_id": TICKET_ID,
            "company_id": COMPANY_B,
        }])
        with self.assertRaises(TenantAdapterError):
            self.adapter.create_ticket(self.tenant_a, {"ticket_id": TICKET_ID})
        self.assertEqual(self.transport.calls[0][2]["json"]["company_id"], COMPANY_A)

    def test_ticket_insert_rejects_caller_supplied_company_id_before_network(self):
        with self.assertRaises(TenantAccessDenied):
            self.adapter.create_ticket(self.tenant_a, {
                "ticket_id": TICKET_ID,
                "company_id": COMPANY_B,
            })
        self.assertEqual(self.transport.calls, [])

    def test_audit_log_insert_attaches_trusted_company_and_verifies_returned_row(self):
        self.transport.response = FakeResponse([{"id": 42, "company_id": COMPANY_B}])
        row = self.adapter.create_audit_log(self.tenant_b, {
            "company_name": "Synthetic Bank B",
            "user_query": "Synthetic question",
            "ai_response": "Synthetic answer",
        })
        method, url, kwargs = self.transport.calls[0]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/rest/v1/nexora_logs"))
        self.assertEqual(kwargs["json"]["company_id"], COMPANY_B)
        self.assertEqual(row["company_id"], COMPANY_B)

    def test_audit_log_insert_rejects_foreign_tenant_response(self):
        self.transport.response = FakeResponse([{"id": 43, "company_id": COMPANY_A}])
        with self.assertRaises(TenantAdapterError):
            self.adapter.create_audit_log(self.tenant_b, {
                "company_name": "Synthetic Bank B",
                "user_query": "Synthetic question",
                "ai_response": "Synthetic answer",
            })

    def test_audit_log_insert_rejects_caller_supplied_company_id_before_network(self):
        with self.assertRaises(TenantAccessDenied):
            self.adapter.create_audit_log(self.tenant_a, {
                "company_name": "Synthetic Bank A",
                "user_query": "Synthetic question",
                "ai_response": "Synthetic answer",
                "company_id": COMPANY_B,
            })
        self.assertEqual(self.transport.calls, [])

    def test_ticket_list_always_uses_context_company_filter(self):
        self.adapter.list_tickets(self.tenant_a, limit=999)
        method, url, kwargs = self.transport.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(url.endswith("/rest/v1/nexora_tickets"))
        self.assertEqual(kwargs["params"]["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(kwargs["params"]["limit"], "200")
        self.assertIn("company_id", kwargs["params"]["select"])

    def test_ticket_list_rejects_foreign_tenant_rows_even_if_filter_was_sent(self):
        self.transport.response = FakeResponse([
            {"company_id": COMPANY_A},
            {"company_id": COMPANY_B},
        ])
        with self.assertRaises(TenantAdapterError):
            self.adapter.list_tickets(self.tenant_a)
        self.assertEqual(
            self.transport.calls[0][2]["params"]["company_id"],
            f"eq.{COMPANY_A}",
        )

    def test_audit_log_list_always_uses_context_company_filter(self):
        self.adapter.list_audit_logs(self.tenant_b, limit=0)
        method, _, kwargs = self.transport.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(kwargs["params"]["company_id"], f"eq.{COMPANY_B}")
        self.assertEqual(kwargs["params"]["limit"], "1")
        self.assertIn("company_id", kwargs["params"]["select"])

    def test_audit_log_list_rejects_foreign_tenant_rows(self):
        self.transport.response = FakeResponse([{"company_id": COMPANY_A}])
        with self.assertRaises(TenantAdapterError):
            self.adapter.list_audit_logs(self.tenant_b)

    def test_known_ticket_id_update_contains_tenant_and_record_filters(self):
        self.transport.response = FakeResponse([{
            "ticket_id": TICKET_ID,
            "company_id": COMPANY_A,
            "email_status": "Sent",
            "delivery_status": "Webhook accepted",
        }])
        row = self.adapter.update_ticket_delivery(
            self.tenant_a,
            ticket_id=TICKET_ID,
            email_status="Sent",
            delivery_status="Webhook accepted",
        )
        method, _, kwargs = self.transport.calls[0]
        self.assertEqual(method, "PATCH")
        self.assertEqual(kwargs["params"]["ticket_id"], f"eq.{TICKET_ID}")
        self.assertEqual(kwargs["params"]["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(kwargs["json"], {
            "email_status": "Sent",
            "delivery_status": "Webhook accepted",
        })
        self.assertEqual(row["company_id"], COMPANY_A)

    def test_update_rejects_response_from_another_tenant(self):
        self.transport.response = FakeResponse([{
            "ticket_id": TICKET_ID,
            "company_id": COMPANY_B,
            "email_status": "Sent",
            "delivery_status": "Updated",
        }])
        with self.assertRaises(TenantAdapterError):
            self.adapter.update_ticket_delivery(
                self.tenant_a,
                ticket_id=TICKET_ID,
                email_status="Sent",
                delivery_status="Updated",
            )

    def test_update_requires_exactly_one_confirmed_row(self):
        for rows in ([], [{}, {}]):
            with self.subTest(rows=rows):
                self.transport.response = FakeResponse(rows)
                with self.assertRaises(TenantAdapterError):
                    self.adapter.update_ticket_delivery(
                        self.tenant_a,
                        ticket_id=TICKET_ID,
                        email_status="Sent",
                        delivery_status="Updated",
                    )

    def test_invalid_context_is_rejected_before_network_access(self):
        with self.assertRaises(TenantAccessDenied):
            self.adapter.list_tickets(None)
        with self.assertRaises(TenantAccessDenied):
            self.adapter.list_audit_logs(object())
        with self.assertRaises(TenantAccessDenied):
            self.adapter.update_ticket_delivery(
                None,
                ticket_id=TICKET_ID,
                email_status="Sent",
                delivery_status="Updated",
            )
        self.assertEqual(self.transport.calls, [])

    def test_invalid_ticket_id_is_rejected_before_network_access(self):
        with self.assertRaises(TenantAccessDenied):
            self.adapter.update_ticket_delivery(
                self.tenant_a,
                ticket_id=f"{TICKET_ID},company_id.eq.{COMPANY_B}",
                email_status="Sent",
                delivery_status="Updated",
            )
        self.assertEqual(self.transport.calls, [])

    def test_non_successful_http_response_fails_closed(self):
        self.transport.response = FakeResponse([], ok=False, status_code=403)
        with self.assertRaises(TenantAdapterError):
            self.adapter.list_tickets(self.tenant_a)

    def test_malformed_list_response_fails_closed(self):
        self.transport.response = FakeResponse({"unexpected": "object"})
        with self.assertRaises(TenantAdapterError):
            self.adapter.list_audit_logs(self.tenant_a)

    def test_adapter_accepts_new_secret_key_in_apikey_only_mode(self):
        adapter = TenantPostgrestAdapter(
            supabase_url="https://synthetic-project.supabase.co",
            server_headers={"apikey": "sb_secret_synthetic"},
            request_fn=self.transport,
        )
        self.assertIsInstance(adapter, TenantPostgrestAdapter)
        self.assertEqual(adapter._headers, {"apikey": "sb_secret_synthetic"})

    def test_adapter_rejects_secret_key_mixed_with_bearer_header(self):
        with self.assertRaises(TenantAdapterError):
            TenantPostgrestAdapter(
                supabase_url="https://synthetic-project.supabase.co",
                server_headers={
                    "apikey": "sb_secret_synthetic",
                    "Authorization": "Bearer unrelated-token",
                },
                request_fn=self.transport,
            )

    def test_adapter_rejects_legacy_jwt_with_mismatched_bearer_header(self):
        with self.assertRaises(TenantAdapterError):
            TenantPostgrestAdapter(
                supabase_url="https://synthetic-project.supabase.co",
                server_headers={
                    "apikey": "eyJsynthetic.payload.signature",
                    "Authorization": "Bearer different.payload.signature",
                },
                request_fn=self.transport,
            )

    def test_adapter_rejects_unknown_or_client_key_formats(self):
        for key in ("synthetic-server-key", "sb_publishable_synthetic", "anon"):
            with self.subTest(key=key), self.assertRaises(TenantAdapterError):
                TenantPostgrestAdapter(
                    supabase_url="https://synthetic-project.supabase.co",
                    server_headers={"apikey": key},
                    request_fn=self.transport,
                )

    def test_adapter_rejects_missing_server_credentials_or_http_transport(self):
        with self.assertRaises(TenantAdapterError):
            TenantPostgrestAdapter(
                supabase_url="https://synthetic-project.supabase.co",
                server_headers={},
                request_fn=self.transport,
            )
        with self.assertRaises(TenantAdapterError):
            TenantPostgrestAdapter(
                supabase_url="https://synthetic-project.supabase.co",
                server_headers={"apikey": "synthetic-server-key"},
                request_fn=self.transport,
            )
        with self.assertRaises(TenantAdapterError):
            TenantPostgrestAdapter(
                supabase_url="https://synthetic-project.supabase.co",
                server_headers={
                    "apikey": "synthetic-server-key",
                    "Authorization": "Basic not-a-bearer-token",
                },
                request_fn=self.transport,
            )
        with self.assertRaises(TenantAdapterError):
            TenantPostgrestAdapter(
                supabase_url="https://synthetic-project.supabase.co",
                server_headers={"apikey": "synthetic"},
                request_fn=None,
            )


if __name__ == "__main__":
    unittest.main()
