import unittest
from types import SimpleNamespace

from tenant_access import TenantAccessDenied
from tenant_identity_bridge import resolve_streamlit_member_tenant, resolve_streamlit_tenant

ISSUER = "https://accounts.google.com"
SUBJECT = "google-subject-123"
COMPANY_A = "dc183534-36d8-46dc-bca8-48a3707ece4f"
COMPANY_B = "6d7c54df-68d1-4e95-b11f-2a29ac3c00f7"
ALLOWLIST = ["owner@example.com"]
NOW = 1_800_000_000


def user(**overrides):
    values = {"is_logged_in": True, "iss": ISSUER, "sub": SUBJECT,
              "email": "owner@example.com", "email_verified": True,
              "iat": NOW - 60, "exp": NOW + 3600}
    values.update(overrides)
    return SimpleNamespace(**values)


def membership(issuer=ISSUER, subject=SUBJECT, company_id=COMPANY_A, **overrides):
    row = {"issuer": issuer, "subject": subject, "company_id": company_id,
           "role": "owner", "enabled": True}
    row.update(overrides)
    return row


class TenantIdentityBridgeTests(unittest.TestCase):
    def test_resolves_trusted_server_side_membership(self):
        calls = []
        def lookup(issuer, subject):
            calls.append((issuer, subject))
            return [membership()]
        context = resolve_streamlit_tenant(
            user=user(), allowed_emails=ALLOWLIST, expected_issuer=ISSUER,
            membership_lookup=lookup, now=NOW)
        self.assertEqual(context.company_id, COMPANY_A)
        self.assertEqual(context.role, "owner")
        self.assertEqual(calls, [(ISSUER, SUBJECT)])

    def test_one_login_can_select_two_independently_verified_companies(self):
        rows = [membership(), membership(company_id=COMPANY_B, role="agent")]
        lookup = lambda issuer, subject: rows
        context_a = resolve_streamlit_member_tenant(
            user=user(email="employee@customer.example"), expected_issuer=ISSUER,
            membership_lookup=lookup, selected_company_id=COMPANY_A, now=NOW)
        context_b = resolve_streamlit_member_tenant(
            user=user(email="employee@customer.example"), expected_issuer=ISSUER,
            membership_lookup=lookup, selected_company_id=COMPANY_B, now=NOW)
        self.assertEqual(context_a.company_id, COMPANY_A)
        self.assertEqual(context_b.company_id, COMPANY_B)
        self.assertEqual(context_b.role, "agent")

    def test_multiple_company_memberships_require_selection(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_member_tenant(
                user=user(email="employee@customer.example"), expected_issuer=ISSUER,
                membership_lookup=lambda *_: [
                    membership(), membership(company_id=COMPANY_B)],
                now=NOW)

    def test_company_selection_not_in_memberships_is_denied(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_member_tenant(
                user=user(email="employee@customer.example"), expected_issuer=ISSUER,
                membership_lookup=lambda *_: [membership()],
                selected_company_id=COMPANY_B, now=NOW)

    def test_member_flow_allows_verified_employee_outside_global_owner_allowlist(self):
        context = resolve_streamlit_member_tenant(
            user=user(email="employee@customer.example"), expected_issuer=ISSUER,
            membership_lookup=lambda issuer, subject: [membership(role="agent")],
            now=NOW)
        self.assertEqual(context.company_id, COMPANY_A)
        self.assertEqual(context.role, "agent")

    def test_member_flow_denies_identity_without_membership(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_member_tenant(
                user=user(email="employee@customer.example"), expected_issuer=ISSUER,
                membership_lookup=lambda *_: [], now=NOW)

    def test_member_flow_rejects_unverified_email_before_lookup(self):
        def lookup(*_args):
            self.fail("Lookup must not run for an unverified email.")
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_member_tenant(
                user=user(email="employee@customer.example", email_verified=False),
                expected_issuer=ISSUER, membership_lookup=lookup, now=NOW)

    def test_rejects_untrusted_issuer_before_lookup(self):
        def lookup(*_args):
            self.fail("Lookup must not run for an untrusted issuer.")
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(
                user=user(iss="https://attacker.example"), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER, membership_lookup=lookup, now=NOW)

    def test_rejects_unverified_or_unapproved_email_before_lookup(self):
        for identity in (user(email_verified=False), user(email="other@example.com")):
            with self.subTest(identity=identity), self.assertRaises(TenantAccessDenied):
                resolve_streamlit_tenant(user=identity, allowed_emails=ALLOWLIST,
                    expected_issuer=ISSUER, membership_lookup=lambda *_: [membership()],
                    now=NOW)

    def test_rejects_logged_out_user(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(is_logged_in=False),
                allowed_emails=ALLOWLIST, expected_issuer=ISSUER,
                membership_lookup=lambda *_: [membership()], now=NOW)

    def test_rejects_missing_membership(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER, membership_lookup=lambda *_: [], now=NOW)

    def test_rejects_duplicate_membership(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER,
                membership_lookup=lambda *_: [membership(), membership()],
                now=NOW)

    def test_rejects_disabled_membership(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER,
                membership_lookup=lambda *_: [membership(enabled=False)], now=NOW)

    def test_fails_closed_when_lookup_raises(self):
        def lookup(*_args):
            raise RuntimeError("database unavailable")
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER, membership_lookup=lookup, now=NOW)

    def test_rejects_missing_lookup_adapter(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER, membership_lookup=None, now=NOW)

    def test_rejects_expired_token_before_lookup(self):
        def lookup(*_args):
            self.fail("Lookup must not run for an expired token.")
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(exp=NOW), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER, membership_lookup=lookup, now=NOW)

    def test_rejects_missing_or_malformed_time_claims(self):
        for claims in ({"iat": None}, {"exp": None}, {"iat": True},
                       {"exp": "not-a-timestamp"}):
            with self.subTest(claims=claims), self.assertRaises(TenantAccessDenied):
                resolve_streamlit_tenant(user=user(**claims), allowed_emails=ALLOWLIST,
                    expected_issuer=ISSUER,
                    membership_lookup=lambda *_: [membership()], now=NOW)

    def test_rejects_extreme_or_negative_numeric_date_claims_without_crashing(self):
        invalid_claims = ({"iat": 10**10000}, {"exp": 10**10000},
                          {"iat": -1}, {"exp": -1})
        for claims in invalid_claims:
            with self.subTest(claims=list(claims)), self.assertRaises(TenantAccessDenied):
                resolve_streamlit_tenant(user=user(**claims), allowed_emails=ALLOWLIST,
                    expected_issuer=ISSUER,
                    membership_lookup=lambda *_: [membership()], now=NOW)

    def test_rejects_invalid_server_clock_without_crashing(self):
        for invalid_now in (10**10000, -1, float("inf"), float("nan")):
            with self.subTest(now_type=type(invalid_now).__name__), self.assertRaises(TenantAccessDenied):
                resolve_streamlit_tenant(user=user(), allowed_emails=ALLOWLIST,
                    expected_issuer=ISSUER,
                    membership_lookup=lambda *_: [membership()], now=invalid_now)

    def test_rejects_future_issued_token_beyond_clock_skew(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(iat=NOW + 61), allowed_emails=ALLOWLIST,
                expected_issuer=ISSUER,
                membership_lookup=lambda *_: [membership()], now=NOW)

    def test_rejects_inconsistent_time_claims(self):
        with self.assertRaises(TenantAccessDenied):
            resolve_streamlit_tenant(user=user(iat=NOW + 100, exp=NOW + 50),
                allowed_emails=ALLOWLIST, expected_issuer=ISSUER,
                membership_lookup=lambda *_: [membership()], now=NOW)


if __name__ == "__main__":
    unittest.main()
