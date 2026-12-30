import unittest
from types import SimpleNamespace

from nexora_auth import (
    is_allowed_identity,
    is_trusted_oidc_issuer,
    normalize_allowed_emails,
    require_nexora_access,
)


class _AccessStopped(Exception):
    pass


class _FakeStreamlit:
    def __init__(self, user, auth_config):
        self.user = user
        self.secrets = {"nexora_auth": auth_config}
        self.sidebar = self

    def login(self):
        pass

    def error(self, _message):
        pass

    def info(self, _message):
        pass

    def caption(self, _message):
        pass

    def write(self, _message):
        pass

    def button(self, *_args, **_kwargs):
        return False

    def stop(self):
        raise _AccessStopped()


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

    def test_access_gate_accepts_exact_configured_issuer(self):
        user = SimpleNamespace(
            is_logged_in=True,
            email="owner@example.com",
            email_verified=True,
            sub="stable-google-subject",
            iss="https://accounts.google.com",
        )
        st = _FakeStreamlit(
            user,
            {
                "enabled": True,
                "allowed_emails": ["owner@example.com"],
                "expected_issuer": "https://accounts.google.com",
            },
        )
        require_nexora_access(st)

    def test_access_gate_rejects_untrusted_issuer(self):
        user = SimpleNamespace(
            is_logged_in=True,
            email="owner@example.com",
            email_verified=True,
            sub="stable-google-subject",
            iss="https://attacker.example",
        )
        st = _FakeStreamlit(
            user,
            {
                "enabled": True,
                "allowed_emails": ["owner@example.com"],
                "expected_issuer": "https://accounts.google.com",
            },
        )
        with self.assertRaises(_AccessStopped):
            require_nexora_access(st)

    def test_access_gate_rejects_missing_issuer_when_pinned(self):
        user = SimpleNamespace(
            is_logged_in=True,
            email="owner@example.com",
            email_verified=True,
            sub="stable-google-subject",
        )
        st = _FakeStreamlit(
            user,
            {
                "enabled": True,
                "allowed_emails": ["owner@example.com"],
                "expected_issuer": "https://accounts.google.com",
            },
        )
        with self.assertRaises(_AccessStopped):
            require_nexora_access(st)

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

    def test_denies_non_string_subject(self):
        self.assertFalse(
            is_allowed_identity(
                "owner@example.com",
                True,
                12345,
                ["owner@example.com"],
            )
        )

    def test_denies_whitespace_padded_subject_without_normalizing_it(self):
        self.assertFalse(
            is_allowed_identity(
                "owner@example.com",
                True,
                " google-subject-123 ",
                ["owner@example.com"],
            )
        )

    def test_denies_non_string_email(self):
        self.assertFalse(
            is_allowed_identity(
                12345,
                True,
                "google-subject-123",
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
