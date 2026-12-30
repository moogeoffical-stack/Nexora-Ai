"""Synthetic tests for tenant notification dispatch contract builders."""
import unittest

from tenant_access import TenantAccessDenied, resolve_tenant_context
from tenant_notification_access import build_tenant_notification_dispatch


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


def event(company_id=COMPANY_A, **overrides):
    result = {
        "event_id": "evt_synthetic_001",
        "company_id": company_id,
        "event_type": "ticket.created",
        "idempotency_key": "idem_synthetic_001",
        "payload": "must not be copied into dispatch plan",
    }
    result.update(overrides)
    return result


def destination(company_id=COMPANY_A, **overrides):
    result = {
        "destination_id": "dest_synthetic_001",
        "company_id": company_id,
        "channel": "email",
        "secret_ref": f"nexora/tenants/{company_id}/alerts",
        "enabled": True,
        "allowed_event_types": ["ticket.created"],
        "recipient": "must-not-be-returned@example.invalid",
        "webhook_url": "https://must-not-be-returned.invalid/hook",
    }
    result.update(overrides)
    return result


class TenantNotificationDispatchTests(unittest.TestCase):
    def setUp(self):
        self.tenant_a = context_for("identity-a", COMPANY_A)
        self.tenant_b = context_for("identity-b", COMPANY_B)

    def test_builds_minimal_dispatch_plan_for_matching_tenant(self):
        plan = build_tenant_notification_dispatch(
            self.tenant_a,
            event=event(),
            destination=destination(),
        )
        self.assertEqual(plan["company_id"], COMPANY_A)
        self.assertEqual(plan["event_id"], "evt_synthetic_001")
        self.assertEqual(plan["destination_id"], "dest_synthetic_001")
        self.assertEqual(plan["channel"], "email")
        self.assertEqual(plan["secret_ref"], f"nexora/tenants/{COMPANY_A}/alerts")
        self.assertNotIn("payload", plan)
        self.assertNotIn("recipient", plan)
        self.assertNotIn("webhook_url", plan)

    def test_rejects_event_owned_by_another_tenant(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_a,
                event=event(company_id=COMPANY_B),
                destination=destination(),
            )

    def test_rejects_destination_owned_by_another_tenant(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_a,
                event=event(),
                destination=destination(company_id=COMPANY_B),
            )

    def test_same_event_id_does_not_allow_cross_tenant_dispatch(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_b,
                event=event(company_id=COMPANY_A),
                destination=destination(company_id=COMPANY_A),
            )

    def test_rejects_disabled_destination(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_a,
                event=event(),
                destination=destination(enabled=False),
            )

    def test_rejects_unapproved_event_type(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_a,
                event=event(event_type="account.balance_changed"),
                destination=destination(allowed_event_types=["ticket.created", "account.balance_changed"]),
            )

    def test_rejects_malformed_event_type(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_a,
                event=event(event_type=["ticket.created"]),
                destination=destination(),
            )

    def test_rejects_destination_that_does_not_allow_event_type(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_a,
                event=event(),
                destination=destination(allowed_event_types=["ticket.status_changed"]),
            )

    def test_rejects_unknown_channel_and_missing_secret_reference(self):
        for changes in (
            {"channel": "sms"},
            {"channel": ["email"]},
            {"secret_ref": ""},
            {"secret_ref": "https://external.invalid/secret"},
            {"secret_ref": f"nexora/tenants/{COMPANY_B}/alerts"},
            {"secret_ref": f"nexora/tenants/{COMPANY_A}/../other-tenant/alerts"},
            {"secret_ref": f"nexora/tenants/{COMPANY_A}/./alerts"},
        ):
            with self.subTest(changes=changes), self.assertRaises(TenantAccessDenied):
                build_tenant_notification_dispatch(
                    self.tenant_a,
                    event=event(),
                    destination=destination(**changes),
                )

    def test_secret_reference_is_bound_to_context_tenant(self):
        with self.assertRaises(TenantAccessDenied):
            build_tenant_notification_dispatch(
                self.tenant_a,
                event=event(),
                destination=destination(
                    secret_ref=f"nexora/tenants/{COMPANY_B}/alerts"
                ),
            )

    def test_rejects_invalid_identifiers_and_idempotency_key(self):
        for event_changes, destination_changes in (
            ({"event_id": "bad id"}, {}),
            ({"idempotency_key": "bad/key"}, {}),
            ({}, {"destination_id": "bad id"}),
        ):
            with self.subTest(event_changes=event_changes, destination_changes=destination_changes):
                with self.assertRaises(TenantAccessDenied):
                    build_tenant_notification_dispatch(
                        self.tenant_a,
                        event=event(**event_changes),
                        destination=destination(**destination_changes),
                    )

    def test_rejects_non_mapping_records(self):
        for event_record, destination_record in (
            (None, destination()),
            (event(), []),
        ):
            with self.subTest(event=event_record, destination=destination_record):
                with self.assertRaises(TenantAccessDenied):
                    build_tenant_notification_dispatch(
                        self.tenant_a,
                        event=event_record,
                        destination=destination_record,
                    )

    def test_dispatch_plan_uses_context_company_id_not_display_fields(self):
        source_event = event(company_name="Tenant B display label")
        source_destination = destination(organization_name="Tenant B")
        plan = build_tenant_notification_dispatch(
            self.tenant_a,
            event=source_event,
            destination=source_destination,
        )
        self.assertEqual(plan["company_id"], COMPANY_A)
        self.assertNotIn("company_name", plan)
        self.assertNotIn("organization_name", plan)


if __name__ == "__main__":
    unittest.main()
