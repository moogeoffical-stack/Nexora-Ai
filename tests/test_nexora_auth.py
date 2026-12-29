import unittest

from nexora_auth import (
    is_allowed_identity,
    is_trusted_oidc_issuer,
    normalize_allowed_emails,
)


class NexoraAuthTests(unittest.TestCase):
    def test_accepts_exact_configured_oidc_issuer(self):
        self.assertTrue(
            is_trusted_oidc_issuer(
                "https://accounts.google.com",
                "https://accounts.google.com",
            )
        )

    def test_denies_unexpected_oidc_issuer(self):
        self.assertFalse(
            is_trusted_oidc_issuer(
                "https://attacker.example",
                "https://accounts.google.com",
            )
        )

    def test_denies_missing_or_non_string_oidc_issuer(self):
        for issuer, expected in [
            ("", "https://accounts.google.com"),
            (None, "https://accounts.google.com"),
            ("https://accounts.google.com", ""),
            ("https://accounts.google.com", None),
        ]:
            with self.subTest(issuer=issuer, expected=expected):
                self.assertFalse(is_trusted_oidc_issuer(issuer, expected))

    def test_issuer_comparison_is_exact_not_whitespace_normalized(self):
        self.assertFalse(
            is_trusted_oidc_issuer(
                " https://accounts.google.com",
                "https://accounts.google.com",
            )
        )

    def test_normalizes_allowlist(self):
        self.assertEqual(
            normalize_allowed_emails([" Owner@Example.com ", "staff@example.com"]),
            {"owner@example.com", "staff@example.com"},
        )

    def test_accepts_comma_separated_allowlist(self):
        self.assertEqual(
            normalize_allowed_emails("Owner@Example.com, staff@example.com"),
            {"owner@example.com", "staff@example.com"},
        )

    def test_allows_verified_approved_identity(self):
        self.assertTrue(
            is_allowed_identity(
                "Owner@Example.com",
                True,
                "google-subject-123",
                ["owner@example.com"],
            )
        )

    def test_denies_unverified_identity(self):
        self.assertFalse(
            is_allowed_identity(
                "owner@example.com",
                False,
                "google-subject-123",
                ["owner@example.com"],
            )
        )

    def test_denies_missing_subject(self):
        self.assertFalse(
            is_allowed_identity(
                "owner@example.com",
                True,
                "",
                ["owner@example.com"],
            )
        )

    def test_denies_unknown_email(self):
        self.assertFalse(
            is_allowed_identity(
                "stranger@example.com",
                True,
                "google-subject-456",
                ["owner@example.com"],
            )
        )

    def test_denies_empty_allowlist(self):
        self.assertFalse(
            is_allowed_identity(
                "owner@example.com",
                True,
                "google-subject-123",
                [],
            )
        )


if __name__ == "__main__":
    unittest.main()
