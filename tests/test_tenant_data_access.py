"""Tests for tenant-scoped PostgREST payload and filter builders."""
import unittest

from tenant_access import TenantAccessDenied, resolve_tenant_context
from tenant_data_access import (
    tenant_filter_params,
    tenant_insert_payload,
    tenant_record_filter_params,
)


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

    def test_record_filter_always_includes_tenant_and_ticket_id(self):
        params = tenant_record_filter_params(
            self.tenant_a,
            record_id_field="ticket_id",
            record_id="NXR-SYNTHETIC-SHARED",
        )
        self.assertEqual(params["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params["ticket_id"], "eq.NXR-SYNTHETIC-SHARED")

    def test_same_known_record_id_is_scoped_differently_for_each_tenant(self):
        params_a = tenant_record_filter_params(
            self.tenant_a,
            record_id_field="ticket_id",
            record_id="NXR-SYNTHETIC-SHARED",
        )
        params_b = tenant_record_filter_params(
            self.tenant_b,
            record_id_field="ticket_id",
            record_id="NXR-SYNTHETIC-SHARED",
        )
        self.assertNotEqual(params_a["company_id"], params_b["company_id"])

    def test_synthetic_read_with_known_shared_ticket_id_is_tenant_scoped(self):
        # In-memory contract test only; this does not call Supabase/PostgREST.
        rows = [
            {"ticket_id": "NXR-SYNTHETIC-SHARED", "company_id": COMPANY_A},
            {"ticket_id": "NXR-SYNTHETIC-SHARED", "company_id": COMPANY_B},
        ]
        params_a = tenant_record_filter_params(
            self.tenant_a,
            record_id_field="ticket_id",
            record_id="NXR-SYNTHETIC-SHARED",
        )
        selected_for_a = [
            row for row in rows
            if row["ticket_id"] == params_a["ticket_id"].removeprefix("eq.")
            and row["company_id"] == params_a["company_id"].removeprefix("eq.")
        ]
        self.assertEqual(selected_for_a, [rows[0]])
        self.assertNotIn(rows[1], selected_for_a)

    def test_synthetic_update_with_known_shared_ticket_id_cannot_target_other_tenant(self):
        # In-memory contract test only; production DB enforcement is not tested.
        rows = [
            {"ticket_id": "NXR-SYNTHETIC-SHARED", "company_id": COMPANY_A, "status": "OPEN"},
            {"ticket_id": "NXR-SYNTHETIC-SHARED", "company_id": COMPANY_B, "status": "OPEN"},
        ]
        params_a = tenant_record_filter_params(
            self.tenant_a,
            record_id_field="ticket_id",
            record_id="NXR-SYNTHETIC-SHARED",
        )
        for row in rows:
            if (
                row["ticket_id"] == params_a["ticket_id"].removeprefix("eq.")
                and row["company_id"] == params_a["company_id"].removeprefix("eq.")
            ):
                row["status"] = "UPDATED-BY-A"
        self.assertEqual(rows[0]["status"], "UPDATED-BY-A")
        self.assertEqual(rows[1]["status"], "OPEN")

    def test_record_filter_rejects_invalid_field_or_empty_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_record_filter_params(
                self.tenant_a,
                record_id_field="company_id",
                record_id="some-id",
            )
        with self.assertRaises(TenantAccessDenied):
            tenant_record_filter_params(
                self.tenant_a,
                record_id_field="ticket_id",
                record_id=" ",
            )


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
