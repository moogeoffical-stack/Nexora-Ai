"""Tests for tenant-scoped PostgREST payload and filter builders."""
import unittest

from tenant_access import TenantAccessDenied, resolve_tenant_context
from tenant_data_access import (
    tenant_filter_params,
    tenant_ticket_list_filter_params,
    tenant_audit_log_list_filter_params,
    tenant_insert_payload,
    tenant_institution_settings_update_payload,
    tenant_knowledge_document_insert_payload,
    tenant_knowledge_document_read_filter_params,
    tenant_knowledge_document_manage_filter_params,
    tenant_institution_settings_filter_params,
    tenant_published_knowledge_filter_params,
    tenant_log_insert_payload,
    tenant_record_filter_params,
    tenant_ticket_status_update_payload,
    tenant_ticket_status_update_filter_params,
)


ISSUER = "https://accounts.google.com"
COMPANY_A = "dc183534-36d8-46dc-bca8-48a3707ece4f"
COMPANY_B = "6d7c54df-68d1-4e95-b11f-2a29ac3c00f7"
SHARED_TICKET_ID = "NXR-SYNTHETIC-SHARED"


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


def synthetic_rows():
    # Same record identifier deliberately exists in both tenants.
    return [
        {"ticket_id": SHARED_TICKET_ID, "company_id": COMPANY_A, "status": "OPEN"},
        {"ticket_id": SHARED_TICKET_ID, "company_id": COMPANY_B, "status": "OPEN"},
    ]


def apply_synthetic_record_filter(rows, params):
    # Simulates the equality semantics of the generated PostgREST filters.
    return [
        row for row in rows
        if all(
            str(row.get(key)) == value.removeprefix("eq.")
            for key, value in params.items()
            if key != "select"
        )
    ]


class TenantFilterTests(unittest.TestCase):
    def setUp(self):
        self.tenant_a = context_for("identity-a", COMPANY_A)
        self.tenant_b = context_for("identity-b", COMPANY_B)

    def test_filter_always_contains_resolved_company_id(self):
        params = tenant_filter_params(self.tenant_a, {"ticket_id": "eq.NXR-SYNTHETIC-A"})
        self.assertEqual(params["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params["ticket_id"], "eq.NXR-SYNTHETIC-A")

    def test_two_tenants_receive_different_mandatory_filters(self):
        params_a = tenant_filter_params(self.tenant_a, {"select": "ticket_id"})
        params_b = tenant_filter_params(self.tenant_b, {"select": "ticket_id"})
        self.assertNotEqual(params_a["company_id"], params_b["company_id"])

    def test_ticket_and_audit_list_filters_always_scope_to_tenant(self):
        for builder in (
            tenant_ticket_list_filter_params,
            tenant_audit_log_list_filter_params,
        ):
            with self.subTest(builder=builder.__name__):
                params_a = builder(self.tenant_a)
                params_b = builder(self.tenant_b)
                self.assertEqual(params_a, {"company_id": f"eq.{COMPANY_A}"})
                self.assertEqual(params_b, {"company_id": f"eq.{COMPANY_B}"})

    def test_ticket_and_audit_list_contracts_do_not_mix_tenant_rows(self):
        synthetic_tables = {
            "tickets": [
                {"ticket_id": "shared", "company_id": COMPANY_A},
                {"ticket_id": "shared", "company_id": COMPANY_B},
            ],
            "logs": [
                {"id": "same-id", "company_id": COMPANY_A},
                {"id": "same-id", "company_id": COMPANY_B},
            ],
        }
        builders = {
            "tickets": tenant_ticket_list_filter_params,
            "logs": tenant_audit_log_list_filter_params,
        }
        for table, rows in synthetic_tables.items():
            for context, expected in (
                (self.tenant_a, COMPANY_A),
                (self.tenant_b, COMPANY_B),
            ):
                with self.subTest(table=table, tenant=expected):
                    selected = apply_synthetic_record_filter(rows, builders[table](context))
                    self.assertEqual(len(selected), 1)
                    self.assertEqual(selected[0]["company_id"], expected)

    def test_caller_cannot_override_company_filter(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_filter_params(self.tenant_a, {"company_id": f"eq.{COMPANY_B}"})

    def test_non_mapping_filters_are_denied(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_filter_params(self.tenant_a, ["company_id"])

    def test_record_filter_always_includes_tenant_and_ticket_id(self):
        params = tenant_record_filter_params(
            self.tenant_a, record_id_field="ticket_id", record_id=SHARED_TICKET_ID
        )
        self.assertEqual(params["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params["ticket_id"], f"eq.{SHARED_TICKET_ID}")

    def test_same_known_record_id_is_scoped_differently_for_each_tenant(self):
        params_a = tenant_record_filter_params(
            self.tenant_a, record_id_field="ticket_id", record_id=SHARED_TICKET_ID
        )
        params_b = tenant_record_filter_params(
            self.tenant_b, record_id_field="ticket_id", record_id=SHARED_TICKET_ID
        )
        self.assertEqual(params_a["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params_b["company_id"], f"eq.{COMPANY_B}")

    def test_each_tenant_reads_only_its_own_row_for_a_shared_record_id(self):
        # In-memory contract test only; this does not call Supabase/PostgREST.
        rows = synthetic_rows()
        for context, expected_company, denied_company in (
            (self.tenant_a, COMPANY_A, COMPANY_B),
            (self.tenant_b, COMPANY_B, COMPANY_A),
        ):
            with self.subTest(company=expected_company):
                params = tenant_record_filter_params(
                    context, record_id_field="ticket_id", record_id=SHARED_TICKET_ID
                )
                selected = apply_synthetic_record_filter(rows, params)
                self.assertEqual(len(selected), 1)
                self.assertEqual(selected[0]["company_id"], expected_company)
                self.assertNotEqual(selected[0]["company_id"], denied_company)

    def test_each_tenant_updates_only_its_own_row_for_a_shared_record_id(self):
        # In-memory contract test only; production DB enforcement is not tested.
        for context, expected_company, other_company in (
            (self.tenant_a, COMPANY_A, COMPANY_B),
            (self.tenant_b, COMPANY_B, COMPANY_A),
        ):
            rows = synthetic_rows()
            with self.subTest(company=expected_company):
                params = tenant_record_filter_params(
                    context, record_id_field="ticket_id", record_id=SHARED_TICKET_ID
                )
                selected = apply_synthetic_record_filter(rows, params)
                self.assertEqual(len(selected), 1)
                selected[0]["status"] = f"UPDATED-BY-{expected_company}"
                other = next(row for row in rows if row["company_id"] == other_company)
                self.assertEqual(other["status"], "OPEN")

    def test_record_filter_rejects_invalid_field_or_empty_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_record_filter_params(self.tenant_a, record_id_field="company_id", record_id="some-id")
        with self.assertRaises(TenantAccessDenied):
            tenant_record_filter_params(self.tenant_a, record_id_field="ticket_id", record_id=" ")
        for unsafe_id in ("NXR-1,company_id.eq." + COMPANY_B, "ticket(id)", "x" * 129):
            with self.subTest(record_id=unsafe_id), self.assertRaises(TenantAccessDenied):
                tenant_record_filter_params(self.tenant_a, record_id_field="ticket_id", record_id=unsafe_id)


class TenantInsertTests(unittest.TestCase):
    def setUp(self):
        self.tenant_a = context_for("identity-a", COMPANY_A)

    def test_insert_attaches_trusted_company_id(self):
        original = {
            "ticket_id": "NXR-SYNTHETIC-A",
            "created_at": "2026-12-29T00:00:00Z",
            "organization_name": "Synthetic Company A",
            "priority": "NORMAL",
            "customer_issue": "Synthetic issue",
            "delivery_status": "Created",
            "email_status": "Pending",
        }
        result = tenant_insert_payload(self.tenant_a, original)
        self.assertEqual(result["company_id"], COMPANY_A)
        self.assertNotIn("company_id", original)
        self.assertEqual(result["ticket_id"], original["ticket_id"])

    def test_insert_rejects_another_tenants_company_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_insert_payload(self.tenant_a, {"ticket_id": "NXR-SYNTHETIC-B", "company_id": COMPANY_B})

    def test_insert_rejects_even_matching_caller_supplied_company_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_insert_payload(self.tenant_a, {"ticket_id": "NXR-SYNTHETIC-A", "company_id": COMPANY_A})

    def test_insert_rejects_non_allowlisted_fields(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_insert_payload(self.tenant_a, {
                "ticket_id": "NXR-SYNTHETIC-A",
                "is_admin": True,
            })

    def test_insert_rejects_non_mapping_payload(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_insert_payload(self.tenant_a, ["not", "a", "mapping"])

    def test_insert_requires_valid_ticket_id(self):
        for payload in (
            {},
            {"ticket_id": ""},
            {"ticket_id": " "},
            {"ticket_id": "x" * 129},
            {"ticket_id": "NXR-1,company_id.eq.injected"},
        ):
            with self.subTest(payload=payload), self.assertRaises(TenantAccessDenied):
                tenant_insert_payload(self.tenant_a, payload)


class TenantAuditLogInsertTests(unittest.TestCase):
    def setUp(self):
        self.tenant_a = context_for("identity-a", COMPANY_A)
        self.tenant_b = context_for("identity-b", COMPANY_B)

    def test_log_insert_attaches_trusted_company_id(self):
        original = {
            "company_name": "Synthetic Company A",
            "user_query": "Synthetic customer question",
            "ai_response": "Synthetic assistant response",
        }
        result = tenant_log_insert_payload(self.tenant_a, original)
        self.assertEqual(result["company_id"], COMPANY_A)
        self.assertNotIn("company_id", original)
        self.assertEqual(result["company_name"], "Synthetic Company A")

    def test_log_insert_rejects_caller_supplied_company_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_log_insert_payload(self.tenant_a, {
                "company_name": "Synthetic Company A",
                "user_query": "Question",
                "ai_response": "Answer",
                "company_id": COMPANY_B,
            })

    def test_log_insert_rejects_missing_or_extra_fields(self):
        for payload in (
            {"company_name": "Synthetic Company A", "user_query": "Question"},
            {
                "company_name": "Synthetic Company A",
                "user_query": "Question",
                "ai_response": "Answer",
                "is_admin": "true",
            },
        ):
            with self.subTest(payload=payload), self.assertRaises(TenantAccessDenied):
                tenant_log_insert_payload(self.tenant_a, payload)

    def test_log_insert_rejects_non_string_values(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_log_insert_payload(self.tenant_a, {
                "company_name": "Synthetic Company A",
                "user_query": "Question",
                "ai_response": None,
            })

    def test_log_reads_are_scoped_to_each_tenant(self):
        # Synthetic contract test only; it does not call Supabase/PostgREST.
        rows = [
            {"id": "42", "company_id": COMPANY_A, "user_query": "A"},
            {"id": "42", "company_id": COMPANY_B, "user_query": "B"},
        ]
        for context, expected in ((self.tenant_a, COMPANY_A), (self.tenant_b, COMPANY_B)):
            params = tenant_record_filter_params(context, record_id_field="id", record_id="42")
            selected = apply_synthetic_record_filter(rows, params)
            self.assertEqual(len(selected), 1)
            self.assertEqual(selected[0]["company_id"], expected)


class TenantTicketStatusUpdateTests(unittest.TestCase):
    def setUp(self):
        self.tenant_a = context_for("identity-a", COMPANY_A)

    def test_allows_only_ticket_delivery_status_fields(self):
        payload = tenant_ticket_status_update_payload(
            self.tenant_a,
            {"email_status": "Sent", "delivery_status": "Webhook accepted"},
        )
        self.assertEqual(payload, {"email_status": "Sent", "delivery_status": "Webhook accepted"})

    def test_rejects_company_id_and_record_id_in_update_body(self):
        for payload in (
            {"company_id": COMPANY_B},
            {"ticket_id": "NXR-SYNTHETIC-B"},
            {"email_status": "Sent", "company_id": COMPANY_A},
        ):
            with self.subTest(payload=payload), self.assertRaises(TenantAccessDenied):
                tenant_ticket_status_update_payload(self.tenant_a, payload)

    def test_rejects_empty_or_non_mapping_update(self):
        for payload in ({}, None, ["email_status", "Sent"]):
            with self.subTest(payload=payload), self.assertRaises(TenantAccessDenied):
                tenant_ticket_status_update_payload(self.tenant_a, payload)

    def test_rejects_invalid_status_values(self):
        for payload in (
            {"email_status": ""},
            {"delivery_status": None},
            {"delivery_status": "x" * 161},
        ):
            with self.subTest(payload=payload), self.assertRaises(TenantAccessDenied):
                tenant_ticket_status_update_payload(self.tenant_a, payload)

    def test_status_update_filter_builder_requires_tenant_and_ticket_id(self):
        for context, expected in (
            (self.tenant_a, COMPANY_A),
            (context_for("identity-b", COMPANY_B), COMPANY_B),
        ):
            params = tenant_ticket_status_update_filter_params(
                context, ticket_id=SHARED_TICKET_ID
            )
            self.assertEqual(params, {
                "ticket_id": f"eq.{SHARED_TICKET_ID}",
                "company_id": f"eq.{expected}",
            })
        with self.assertRaises(TenantAccessDenied):
            tenant_ticket_status_update_filter_params(
                self.tenant_a, ticket_id=f"{SHARED_TICKET_ID},company_id.eq.{COMPANY_B}"
            )

    def test_status_update_uses_tenant_and_record_filters_together(self):
        # Contract test: update body is allowlisted while URL filters carry
        # both the trusted tenant ID and the ticket ID.
        for context, expected_company, other_company in (
            (self.tenant_a, COMPANY_A, COMPANY_B),
            (context_for("identity-b", COMPANY_B), COMPANY_B, COMPANY_A),
        ):
            with self.subTest(company=expected_company):
                # Use fresh fixtures per tenant so one subtest cannot mutate
                # the rows observed by the next subtest.
                rows = synthetic_rows()
                filters = tenant_record_filter_params(
                    context,
                    record_id_field="ticket_id",
                    record_id=SHARED_TICKET_ID,
                )
                payload = tenant_ticket_status_update_payload(
                    context, {"delivery_status": "Updated in synthetic test"}
                )
                self.assertEqual(filters["company_id"], f"eq.{expected_company}")
                self.assertEqual(filters["ticket_id"], f"eq.{SHARED_TICKET_ID}")
                self.assertEqual(payload, {"delivery_status": "Updated in synthetic test"})
                self.assertNotIn("company_id", payload)

                selected = apply_synthetic_record_filter(rows, filters)
                self.assertEqual(len(selected), 1)
                selected[0].update(payload)
                other = next(row for row in rows if row["company_id"] == other_company)
                self.assertEqual(other["status"], "OPEN")
                self.assertNotIn("delivery_status", other)


class TenantInstitutionSettingsTests(unittest.TestCase):
    def setUp(self):
        self.owner = context_for("settings-owner", COMPANY_A)
        self.agent = resolve_tenant_context(
            issuer=ISSUER,
            subject="settings-agent",
            expected_issuer=ISSUER,
            membership_rows=[{
                "issuer": ISSUER, "subject": "settings-agent",
                "company_id": COMPANY_A, "role": "agent", "enabled": True,
            }],
        )

    def test_owner_settings_patch_uses_strict_allowlist(self):
        payload = tenant_institution_settings_update_payload(
            self.owner,
            {"institution_name": "Synthetic Bank A", "default_language": "en"},
        )
        self.assertEqual(payload["institution_name"], "Synthetic Bank A")

    def test_settings_reject_credentials_urls_and_tenant_fields(self):
        for payload in (
            {"company_id": COMPANY_B},
            {"role": "owner"},
            {"support_webhook_url": "https://attacker.invalid"},
            {"api_key": "synthetic-secret"},
            {"support_email": ""},
        ):
            with self.subTest(payload=payload), self.assertRaises(TenantAccessDenied):
                tenant_institution_settings_update_payload(self.owner, payload)

    def test_agent_cannot_modify_institution_settings(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_institution_settings_update_payload(
                self.agent, {"institution_name": "Changed by agent"}
            )


class TenantKnowledgeBaseTests(unittest.TestCase):
    def setUp(self):
        self.owner_a = context_for("kb-owner-a", COMPANY_A)
        self.owner_b = context_for("kb-owner-b", COMPANY_B)
        self.agent_a = resolve_tenant_context(
            issuer=ISSUER,
            subject="kb-agent-a",
            expected_issuer=ISSUER,
            membership_rows=[{
                "issuer": ISSUER, "subject": "kb-agent-a",
                "company_id": COMPANY_A, "role": "agent", "enabled": True,
            }],
        )

    def test_insert_attaches_trusted_tenant_and_accepts_safe_document(self):
        payload = tenant_knowledge_document_insert_payload(
            self.owner_a,
            {
                "document_id": "policy-001",
                "title": "Synthetic policy",
                "content": "Synthetic approved content.",
                "content_type": "text/markdown",
                "status": "published",
            },
        )
        self.assertEqual(payload["company_id"], COMPANY_A)
        self.assertEqual(payload["document_id"], "policy-001")

    def test_agent_cannot_create_or_publish_knowledge_documents(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_knowledge_document_insert_payload(
                self.agent_a,
                {
                    "document_id": "policy-002", "title": "Draft",
                    "content": "Synthetic", "content_type": "text/plain",
                    "status": "draft",
                },
            )

    def test_document_insert_rejects_caller_tenant_and_unapproved_fields(self):
        base = {
            "document_id": "policy-003", "title": "Policy",
            "content": "Synthetic", "content_type": "text/plain",
            "status": "draft",
        }
        for payload in (
            {**base, "company_id": COMPANY_B},
            {**base, "secret": "not-allowed"},
            {**base, "status": "archived"},
            {**base, "content_type": "application/octet-stream"},
        ):
            with self.subTest(payload=payload), self.assertRaises(TenantAccessDenied):
                tenant_knowledge_document_insert_payload(self.owner_a, payload)

    def test_published_knowledge_filter_is_tenant_scoped(self):
        params_a = tenant_published_knowledge_filter_params(
            self.owner_a, {"document_id": "eq.shared-doc"}
        )
        params_b = tenant_published_knowledge_filter_params(
            self.owner_b, {"document_id": "eq.shared-doc"}
        )
        self.assertEqual(params_a["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params_b["company_id"], f"eq.{COMPANY_B}")
        self.assertEqual(params_a["status"], "eq.published")
        self.assertEqual(params_b["status"], "eq.published")

    def test_published_filter_rejects_caller_status_override(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_published_knowledge_filter_params(
                self.owner_a, {"status": "eq.draft"}
            )

    def test_published_filter_rejects_query_injection_and_unknown_filters(self):
        for filters in (
            {"document_id": "eq.doc,company_id.eq." + COMPANY_B},
            {"document_id": "eq." + "x" * 129},
            {"title": "eq.anything"},
        ):
            with self.subTest(filters=filters), self.assertRaises(TenantAccessDenied):
                tenant_published_knowledge_filter_params(self.owner_a, filters)

    def test_knowledge_read_rejects_missing_or_untrusted_context(self):
        for invalid_context in (None, object()):
            with self.subTest(context_type=type(invalid_context).__name__), self.assertRaises(TenantAccessDenied):
                tenant_knowledge_document_read_filter_params(
                    invalid_context, document_id="policy-1"
                )

    def test_agent_read_rejects_malformed_document_id(self):
        with self.assertRaises(TenantAccessDenied):
            tenant_knowledge_document_read_filter_params(
                self.agent_a, document_id="doc,company_id.eq." + COMPANY_B
            )


    def test_settings_lookup_is_always_tenant_scoped(self):
        params_a = tenant_institution_settings_filter_params(self.owner_a)
        params_b = tenant_institution_settings_filter_params(self.owner_b)
        self.assertEqual(params_a["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params_b["company_id"], f"eq.{COMPANY_B}")

    def test_agent_reads_only_published_knowledge_document(self):
        params = tenant_knowledge_document_read_filter_params(
            self.agent_a, document_id="shared-doc"
        )
        self.assertEqual(params["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params["document_id"], "eq.shared-doc")
        self.assertEqual(params["status"], "eq.published")

    def test_owner_can_read_draft_but_agent_cannot(self):
        owner_params = tenant_knowledge_document_read_filter_params(
            self.owner_a, document_id="draft-doc"
        )
        self.assertEqual(owner_params["company_id"], f"eq.{COMPANY_A}")
        self.assertNotIn("status", owner_params)
        agent_params = tenant_knowledge_document_read_filter_params(
            self.agent_a, document_id="draft-doc"
        )
        self.assertEqual(agent_params["status"], "eq.published")

    def test_only_owner_admin_can_manage_knowledge_document(self):
        params = tenant_knowledge_document_manage_filter_params(
            self.owner_a, document_id="policy-1"
        )
        self.assertEqual(params["company_id"], f"eq.{COMPANY_A}")
        self.assertEqual(params["document_id"], "eq.policy-1")
        with self.assertRaises(TenantAccessDenied):
            tenant_knowledge_document_manage_filter_params(
                self.agent_a, document_id="policy-1"
            )



if __name__ == "__main__":
    unittest.main()
