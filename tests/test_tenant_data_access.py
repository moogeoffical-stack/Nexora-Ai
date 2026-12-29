"""Tests for tenant-scoped PostgREST payload and filter builders."""
import unittest

from tenant_access import TenantAccessDenied, resolve_tenant_context
from tenant_data_access import tenant_filter_params, tenant_insert_payload


ISSUER = "https://accounts.google.com"
COMPANY_A = "dc183534-36d8-46dc-bca8-48a3707ece4f"
COMPANY_B = "6d7c54df-68d1-4e95-b11f-2a29ac3c00f7"


def context_for(subject, company_id):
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


class TenantFilterTests(unittest.TestCase):
    def setUp(self):
        self.tenant_a = context_for("identity-a", COMPANY_A)
        self.tenant_b = context_for("identity-b", COMPANY_B)

    def test_filter_always_contains_resolved_company_id(self):
        params = tenant_filter_params(
            self.tenant_a,
            {"ticket_id": "eq.NXR-SYNTHETIC-A"},
        )
        self.assertEqual(params["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params["ticket_id"], "eq.NXR-SYNTHETIC-A")

    def test_two_tenants_receive_different_mandatory_filters(self):
        params_a = tenant_filter_params(self.tenant_a, {"select": "ticket_id"})
        params_b = tenant_filter_params(self.tenant_b, {"select": "ticket_id"})
        self.assertNotEqual(params_a["company_id"], params_b["company_id"])

    def test_caller_cannot_override_company_filter(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_filter_params(
                self.tenant_a,
                {"company_id": f"eq.{COMPANY_B}"},
            )

    def test_non_mapping_filters_are_denied(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_filter_params(self.tenant_a, ["company_id"])


class TenantInsertTests(unittest.TestCase):
    def setUp(self):
        self.tenant_a = context_for("identity-a", COMPANY_A)

    def test_insert_attaches_trusted_company_id(self):
        original = {"ticket_id": "NXR-SYNTHETIC-A", "priority": "NORMAL"}
        result = tenant_insert_payload(self.tenant_a, original)
        self.assertEqual(result["company_id"], COMPANY_A)
        self.assertNotIn("company_id", original)

    def test_insert_rejects_another_tenants_company_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_insert_payload(
                self.tenant_a,
                {"ticket_id": "NXR-SYNTHETIC-B", "company_id": COMPANY_B},
            )

    def test_insert_rejects_even_matching_caller_supplied_company_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_insert_payload(
                self.tenant_a,
                {"ticket_id": "NXR-SYNTHETIC-A", "company_id": COMPANY_A},
            )

    def test_insert_rejects_non_mapping_payload(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_insert_payload(self.tenant_a, ["not", "a", "mapping"])


if __name__ == "__main__":
    unittest.main()
