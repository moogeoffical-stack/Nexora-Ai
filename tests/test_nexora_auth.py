import unittest

from nexora_auth import is_allowed_identity, normalize_allowed_emails


class NexoraAuthTests(unittest.TestCase):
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
