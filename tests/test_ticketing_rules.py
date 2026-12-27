import unittest

from ticketing_rules import enforce_ticket_confirmation, has_explicit_ticket_request


class ExplicitTicketIntentTests(unittest.TestCase):
    def test_create_business_account_ticket(self):
        self.assertTrue(has_explicit_ticket_request(
            "Please create a support ticket for a demo business account opening request."
        ))

    def test_confirm_ticket_creation(self):
        self.assertTrue(has_explicit_ticket_request(
            "Yes, please create the support ticket for this inquiry."
        ))

    def test_record_inquiry_as_ticket(self):
        self.assertTrue(has_explicit_ticket_request(
            "Please record this inquiry as a support ticket."
        ))

    def test_somali_ticket_request(self):
        self.assertTrue(has_explicit_ticket_request("Fadlan ii samee tigidh."))

    def test_information_question_does_not_create_ticket(self):
        self.assertFalse(has_explicit_ticket_request(
            "What documents are required to open a business account?"
        ))

    def test_no_id_rejects_fabricated_success_claim(self):
        result = enforce_ticket_confirmation(
            "SUPPORT TICKET CREATED: TCK-84920. Successfully saved in database.",
            None,
        )
        self.assertIn("No support ticket has been created", result)
        self.assertNotIn("TCK-84920", result)

    def test_verified_id_replaces_model_generated_id(self):
        result = enforce_ticket_confirmation(
            "SUPPORT TICKET CREATED: TCK-84920\nYour inquiry is recorded.",
            "NXR-261227-ABC1234567",
        )
        self.assertIn("NXR-261227-ABC1234567", result)
        self.assertNotIn("TCK-84920", result)


if __name__ == "__main__":
    unittest.main()
