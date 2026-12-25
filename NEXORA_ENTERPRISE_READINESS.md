# Nexora AI — Enterprise Readiness Plan

Last reviewed: 2026-12-25

## Current product boundary

Nexora AI is an MVP suitable for controlled demonstrations with synthetic or non-sensitive test data. It is not approved for live banking operations, production customer records, financial transactions, or regulated decision-making.

The six Strategic Intelligence Center workspaces are bounded MVP tools. They do not connect to live institutional systems:
- AI Agents: produces a proposed workflow plan; it does not execute external actions.
- Fraud & Cybersecurity: rule-based manual text triage; not live fraud detection and not a fraud finding.
- Banking Intelligence: searches only the currently configured approved Knowledge Base.
- Customer Intelligence: summarizes current Streamlit-session interaction records only.
- Compliance & Governance: configuration checklist only; not legal advice, certification, or an audit.
- Predictive Analytics: descriptive session trend only; not a trained forecasting model.

## Verified in the current development history

- Fraud & Cybersecurity manual triage was exercised with HIGH and MEDIUM examples, including an explicit password/PIN denial.
- The six workspaces were manually opened and exercised at MVP level.
- Supabase ticket insertion and audit-log writing were previously verified in a test session.
- Local security self-test previously reported 6/6 checks passed.
- The app reports a configured support webhook, but configuration alone is not proof of successful end-to-end delivery or human response.

These are development checks, not an independent security assessment or production certification.

## Work added in this readiness pass

- Added deterministic unit tests for the manual risk triage helper in `tests/test_intelligence_center.py`.
- Expanded GitHub Actions to compile the Python modules and run those regression tests on pushes and pull requests.
- This CI workflow does not require customer data or production secrets.

## Required before a real institutional pilot

### 1. Identity and authorization
- Configure an organization-approved OpenID Connect identity provider.
- Require authentication before exposing customer or institutional workspace data.
- Implement authorization separately from authentication: explicit roles and permissions for administrator, support staff, auditor, and customer.
- Verify server-side authorization for every read/write operation; hiding a UI tab is not access control.
- Do not use a shared demo login for real customer records.

Streamlit's built-in OIDC support identifies a user but does not itself implement application authorization. See the official Streamlit authentication guide:
https://docs.streamlit.io/develop/concepts/connections/authentication

### 2. Tenant isolation
- Define a stable organization/tenant identifier from a trusted server-side identity mapping.
- Add tenant ownership to every tenant-scoped database record.
- Enforce tenant isolation with Supabase Row Level Security policies based on verified identity claims.
- Test that one tenant cannot read, change, or delete another tenant's tickets, logs, settings, or knowledge base.
- Keep public/anon access restricted; do not grant broad SELECT access to anon.

### 3. Secrets and integration safety
- Keep service-role/secret keys only in server-side secret storage; never commit them or display them.
- Keep the current anon ticket-insert policy narrow and do not loosen it to make dashboards work.
- Test webhook HTTPS, authentication/signature validation, replay handling, timeouts, retries, and duplicate delivery.
- Confirm the receiving system acknowledges events; a configured URL is not proof a human received a ticket.
- Configure Gmail only if required; verify with a no-customer-data test.

### 4. Data protection and operations
- Approve data classification, minimization, retention, deletion, backup, and incident-response procedures.
- Extend masking tests to phone numbers, account identifiers, identity numbers, and other locally relevant sensitive fields before storing or forwarding data.
- Add monitoring for failures, access events, rate limits, and unusual activity without logging secrets.
- Review dependency versions and scan dependencies and repository secrets.
- Complete an independent penetration test and a privacy/security review.

### 5. Institutional approval
- The institution must supply and approve its current policies, knowledge base, access model, and escalation contacts.
- Obtain the institution's legal, compliance, security, and risk approvals for its jurisdiction.
- Run a time-limited pilot with synthetic or explicitly approved test data before any production rollout.

## Deployment gate

Do not mark the product as bank-production-ready until identity, authorization, tenant isolation, security testing, operational recovery, and institutional approvals have been independently verified.
