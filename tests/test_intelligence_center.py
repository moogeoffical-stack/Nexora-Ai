import unittest

from intelligence_center import detect_manual_risk_signals


class ManualRiskSignalTests(unittest.TestCase):
    def test_credential_request_is_high(self):
        hits, level, reasons = detect_manual_risk_signals(
            "Enter your password and PIN to verify your account."
        )
        self.assertEqual(level, "HIGH")
        self.assertIn("Credential or OTP request", hits)
        self.assertTrue(reasons)

    def test_explicit_denial_is_not_credential_request(self):
        hits, level, _ = detect_manual_risk_signals(
            "I received a suspicious email asking me to update my bank details. "
            "It does not ask for my password or PIN."
        )
        self.assertEqual(level, "MEDIUM")
        self.assertIn("Bank-detail change request", hits)
        self.assertNotIn("Credential or OTP request", hits)

    def test_phishing_language_is_high(self):
        hits, level, _ = detect_manual_risk_signals(
            "Your account is suspended. Click this link to verify your account."
        )
        self.assertEqual(level, "HIGH")
        self.assertIn("Impersonation / phishing", hits)

    def test_unknown_transaction_is_high(self):
        hits, level, _ = detect_manual_risk_signals(
            "I found an unknown transaction on my account."
        )
        self.assertEqual(level, "HIGH")
        self.assertIn("Unknown transaction", hits)

    def test_bank_detail_change_only_is_medium(self):
        hits, level, _ = detect_manual_risk_signals(
            "Please update your bank account details."
        )
        self.assertEqual(level, "MEDIUM")
        self.assertEqual(hits, ["Bank-detail change request"])


    def test_somali_credential_request_is_high(self):
        hits, level, reasons = detect_manual_risk_signals(
            "Waxay iga codsanaysaa password-kayga iyo PIN-kayga si aan u xaqiijiyo akoonkayga."
        )
        self.assertEqual(level, "HIGH")
        self.assertIn("Credential or OTP request", hits)
        self.assertTrue(reasons)

    def test_somali_negated_credential_request_is_not_high(self):
        hits, level, _ = detect_manual_risk_signals(
            "Ma codsanayo password ama PIN."
        )
        self.assertNotIn("Credential or OTP request", hits)
        self.assertNotEqual(level, "HIGH")

    def test_somali_bank_detail_update_is_medium(self):
        hits, level, _ = detect_manual_risk_signals(
            "Waxaan helay email iga codsanaya inaan cusboonaysiiyo faahfaahinta bangigayga. "
            "Ma codsanayo password ama PIN."
        )
        self.assertEqual(level, "MEDIUM")
        self.assertIn("Bank-detail change request", hits)
        self.assertNotIn("Credential or OTP request", hits)

    def test_somali_account_closure_link_pressure_is_high(self):
        hits, level, _ = detect_manual_risk_signals(
            "Bangiga ayaa la sheegay inuu ii soo diray fariin sheegaysa in "
            "akoontaygu xirmayo haddii aanan isla markiiba gujin link-ga "
            "oo aan gelin xogtayda."
        )
        self.assertEqual(level, "HIGH")
        self.assertIn("Impersonation / phishing", hits)

    def test_unmatched_text_is_low(self):
        hits, level, _ = detect_manual_risk_signals(
            "What time does the branch open?"
        )
        self.assertEqual(level, "LOW")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()


    def test_account_closing_clicking_link_and_entering_data_is_high(self):
        hits, level, reasons = detect_manual_risk_signals(
            "Account closing if not clicking link and entering my data."
        )
        self.assertEqual(level, "HIGH")
        self.assertIn("Impersonation / phishing", hits)
        self.assertTrue(reasons)

    def test_account_closure_link_data_pressure_without_credentials_is_high(self):
        hits, level, reasons = detect_manual_risk_signals(
            "My bank account is closing. Click this link and enter your personal information."
        )
        self.assertEqual(level, "HIGH")
        self.assertIn("Impersonation / phishing", hits)
        self.assertTrue(reasons)
