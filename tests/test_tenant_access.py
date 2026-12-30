"""Unit tests for Nexora's fail-closed tenant membership primitives."""
import unittest

from tenant_access import (
    TenantAccessDenied, TenantContext, require_role,
    resolve_tenant_context, resolve_tenant_context_with_lookup,
)

ISSUER = "https://accounts.google.com"
SUBJECT = "google-oidc-subject-example"
COMPANY_ID = "dc183534-36d8-46dc-bca8-48a3707ece4f"
COMPANY_B = "6d7c54df-68d1-4e95-b11f-2a29ac3c00f7"


def row(**overrides):
    value = {"issuer": ISSUER, "subject": SUBJECT, "company_id": COMPANY_ID,
             "role": "owner", "enabled": True}
    value.update(overrides)
    return value


class ResolveTenantContextTests(unittest.TestCase):
    def test_resolves_one_enabled_membership(self):
        context = resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
            expected_issuer=ISSUER, membership_rows=[row()])
        self.assertEqual(context.company_id, COMPANY_ID)
        self.assertEqual(context.role, "owner")
        self.assertEqual(context.issuer, ISSUER)
        self.assertEqual(context.subject, SUBJECT)

    def test_same_identity_can_select_each_of_multiple_companies(self):
        rows = [row(), row(company_id=COMPANY_B, role="agent")]
        context_a = resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
            expected_issuer=ISSUER, membership_rows=rows, selected_company_id=COMPANY_ID)
        context_b = resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
            expected_issuer=ISSUER, membership_rows=rows, selected_company_id=COMPANY_B)
        self.assertEqual(context_a.company_id, COMPANY_ID)
        self.assertEqual(context_a.role, "owner")
        self.assertEqual(context_b.company_id, COMPANY_B)
        self.assertEqual(context_b.role, "agent")

    def test_multiple_memberships_require_explicit_selection(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER,
                membership_rows=[row(), row(company_id=COMPANY_B)])

    def test_selected_company_without_membership_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row()],
                selected_company_id=COMPANY_B)

    def test_invalid_selected_company_id_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row()],
                selected_company_id="not-a-uuid")

    def test_unknown_identity_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject="unknown-subject",
                expected_issuer=ISSUER, membership_rows=[row()])

    def test_wrong_issuer_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer="https://attacker.example", subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row()])

    def test_whitespace_padded_issuer_is_denied_not_normalized(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=f" {ISSUER}", subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row()])

    def test_whitespace_padded_expected_issuer_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=f"{ISSUER} ", membership_rows=[row()])

    def test_whitespace_padded_subject_is_denied_not_normalized(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=f" {SUBJECT}",
                expected_issuer=ISSUER, membership_rows=[row()])

    def test_disabled_membership_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row(enabled=False)])

    def test_duplicate_memberships_are_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER,
                membership_rows=[row(), row(role="agent")])

    def test_membership_lookup_exception_is_denied(self):
        def failing_lookup():
            yield row()
            raise RuntimeError("synthetic database lookup failure")
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=failing_lookup())

    def test_non_mapping_membership_row_does_not_grant_access(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[None, "not-a-row"])

    def test_malformed_row_fails_closed_even_if_valid_membership_is_also_present(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row(), None])

    def test_invalid_role_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row(role="superadmin")])

    def test_invalid_company_id_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_rows=[row(company_id="not-a-uuid")])

    def test_missing_identity_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject="",
                expected_issuer=ISSUER, membership_rows=[row()])

    def test_non_string_identity_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context(issuer=ISSUER, subject=12345,
                expected_issuer=ISSUER, membership_rows=[row()])

    def test_direct_context_construction_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            TenantContext(company_id=COMPANY_ID, role="owner",
                issuer=ISSUER, subject=SUBJECT)


class RoleGuardTests(unittest.TestCase):
    def setUp(self):
        self.context = resolve_tenant_context(issuer=ISSUER, subject=SUBJECT,
            expected_issuer=ISSUER, membership_rows=[row(role="agent")])

    def test_allowed_role_passes(self):
        require_role(self.context, "agent", "admin")

    def test_disallowed_role_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            require_role(self.context, "owner", "admin")

    def test_untrusted_context_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            require_role({"role": "owner"}, "owner")

    def test_context_built_without_resolver_seal_is_denied(self):
        forged = object.__new__(TenantContext)
        object.__setattr__(forged, "company_id", COMPANY_ID)
        object.__setattr__(forged, "role", "owner")
        object.__setattr__(forged, "issuer", ISSUER)
        object.__setattr__(forged, "subject", SUBJECT)
        with self.assertRaises(TenantAccessDenied):
            require_role(forged, "owner")


class TrustedLookupAdapterTests(unittest.TestCase):
    def test_exact_identity_is_passed_to_lookup(self):
        calls = []
        def lookup(issuer, subject):
            calls.append((issuer, subject))
            return [row()]
        context = resolve_tenant_context_with_lookup(issuer=ISSUER,
            subject=SUBJECT, expected_issuer=ISSUER, membership_lookup=lookup)
        self.assertEqual(calls, [(ISSUER, SUBJECT)])
        self.assertEqual(context.company_id, COMPANY_ID)

    def test_selected_company_is_checked_against_lookup_rows(self):
        rows = [row(), row(company_id=COMPANY_B, role="agent")]
        context = resolve_tenant_context_with_lookup(issuer=ISSUER,
            subject=SUBJECT, expected_issuer=ISSUER,
            membership_lookup=lambda *_: rows, selected_company_id=COMPANY_B)
        self.assertEqual(context.company_id, COMPANY_B)
        self.assertEqual(context.role, "agent")

    def test_lookup_rejects_untrusted_metadata_arguments(self):
        with self.assertRaises(TypeError):
            resolve_tenant_context_with_lookup(
                issuer=ISSUER, subject=SUBJECT, expected_issuer=ISSUER,
                membership_lookup=lambda _issuer, _subject: [row()],
                email="owner@example.com", company_id=COMPANY_ID, role="owner")

    def test_malformed_subject_is_rejected_before_lookup(self):
        calls = []
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context_with_lookup(issuer=ISSUER, subject=" ",
                expected_issuer=ISSUER, membership_lookup=lambda *_args: calls.append(True))
        self.assertEqual(calls, [])

    def test_lookup_exception_fails_closed(self):
        def lookup(_issuer, _subject):
            raise RuntimeError("synthetic failure")
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context_with_lookup(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_lookup=lookup)

    def test_invalid_lookup_result_fails_closed(self):
        for invalid in (None, "not rows", {"issuer": ISSUER}):
            with self.subTest(invalid=invalid), self.assertRaises(TenantAccessDenied):
                resolve_tenant_context_with_lookup(issuer=ISSUER, subject=SUBJECT,
                    expected_issuer=ISSUER, membership_lookup=lambda _issuer, _subject: invalid)

    def test_non_callable_lookup_fails_closed(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context_with_lookup(issuer=ISSUER, subject=SUBJECT,
                expected_issuer=ISSUER, membership_lookup=None)

    def test_wrong_issuer_rejected_before_lookup(self):
        calls = []
        with self.assertRaises(TenantAccessDenied):
            resolve_tenant_context_with_lookup(issuer="https://attacker.example",
                subject=SUBJECT, expected_issuer=ISSUER,
                membership_lookup=lambda *_args: calls.append(True))
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
