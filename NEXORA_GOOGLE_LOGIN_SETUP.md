# Nexora AI — Google Login and Access-Control Plan

Last reviewed: 2026-12-28

## Decision

Use Google OpenID Connect (OIDC) as the first identity provider. Keep the current public demonstration workflow unchanged until Google credentials, the production redirect URL, and an approved access list are configured.

## Important current security boundary

The current Streamlit app does not enforce login or application roles. Its workspace includes institution settings, support tickets, audit logs, and operational controls. Anyone who can reach the deployed app may be able to open those screens. Therefore:

- Use only synthetic or non-sensitive demonstration data.
- Do not enter real customer, account, card, transaction, employee, or confidential bank information.
- Do not treat a private-looking app URL as authentication or authorization.
- Do not announce the app as ready for a live institutional pilot.

## Google OIDC configuration

Streamlit's built-in OIDC flow supports Google. The deployment configuration requires:

- `redirect_uri`: the exact deployed app URL ending in `/oauth2callback`.
- `cookie_secret`: a strong, randomly generated secret stored only in Streamlit Secrets.
- `client_id` and `client_secret`: created in the approved Google Cloud project.
- `server_metadata_url`: `https://accounts.google.com/.well-known/openid-configuration`.

Example shape only — replace placeholders in Streamlit Secrets, never commit this file or values to GitHub:

```toml
[auth]
redirect_uri = "https://nexora-ai-ualnuvcxyab2kmqw2o5tcc.streamlit.app/oauth2callback"
cookie_secret = "REPLACE_WITH_A_LONG_RANDOM_SECRET"
client_id = "REPLACE_WITH_GOOGLE_CLIENT_ID"
client_secret = "REPLACE_WITH_GOOGLE_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

Register this exact redirect URI in Google Cloud: `https://nexora-ai-ualnuvcxyab2kmqw2o5tcc.streamlit.app/oauth2callback`. It is derived from the deployed app URL supplied by the project owner. If the app URL changes, update both Streamlit Secrets and Google Cloud to match. Do not paste credentials into ChatGPT, GitHub, source code, screenshots, or public issue trackers.

Streamlit's OIDC support requires a compatible Streamlit version and Authlib. Check the deployed Streamlit version and test dependency compatibility before changing `requirements.txt`. Do not upgrade production dependencies blindly.

## Authorization must be separate from login

A successful Google login proves an identity; it does not decide what that person may do. Before enabling access to the current dashboard:

1. Identify each user by the verified OIDC subject (`sub`), not by a user-editable display name.
2. Require a verified email claim when using email for account administration.
3. Maintain an explicit server-controlled allowlist and role mapping.
4. Default unknown users to deny.
5. Define least-privilege roles, for example:
   - Admin: approved institution configuration and user administration.
   - Support staff: assigned support tickets only.
   - Auditor: read-only approved audit views.
   - Customer: only their own permitted support interactions.
6. Enforce permissions in server-side functions for every database read, write, export, and integration action. Hiding a tab or button is not authorization.
7. Log security-relevant access decisions without recording tokens, passwords, or unnecessary personal data.

Do not infer institution membership from a Gmail address or email domain alone. Institution administrators must approve the identity-to-organization mapping.

## Tenant isolation design gate

Before multiple organizations use the same deployment:

- Define a trusted tenant ID for every approved identity.
- Add tenant ownership to tickets, logs, institution settings, and knowledge-base records.
- Enforce tenant-scoped reads and writes with Supabase RLS using trusted identity claims or a server-controlled mapping.
- Test cross-tenant denial for read, insert, update, delete, export, and webhook delivery.
- Keep the existing public/anon ticket INSERT-only policy narrow. Never grant anon broad SELECT, UPDATE, or DELETE access to make the dashboard work.
- Keep server-side secret keys out of the browser and out of user-visible output.

## Safe rollout order

1. Confirm the deployed app URL and the actual Streamlit version.
2. Create the Google OIDC client and register the exact callback URL.
3. Add credentials only to Streamlit Secrets.
4. Implement a feature-flagged login gate with a fail-closed behavior when authentication is enabled.
5. Implement server-side role checks and a deny-by-default allowlist.
6. Design and test tenant-scoped database policies before adding tenant data.
7. Run regression tests and verify login, logout, blocked unknown users, role boundaries, and cross-tenant denial using synthetic accounts/data.
8. Only then consider a controlled institution-approved pilot.

## Official reference

- Streamlit authentication guide: https://docs.streamlit.io/develop/concepts/connections/authentication
- Streamlit `st.login` API: https://docs.streamlit.io/develop/api-reference/user/st.login

## Implemented in the feature branch

- Added an optional Google OIDC access gate in `nexora_auth.py`.
- The gate is inactive unless `[nexora_auth].enabled = true` is explicitly set in Streamlit Secrets.
- When enabled, the gate requires a signed-in Google identity, a verified email claim, a stable OIDC subject, and an exact match against the server-side email allowlist.
- Empty allowlists and unknown/unverified identities are denied by default.
- Added unit tests for allowlist normalization and allow/deny decisions.
- Added the authentication module to the GitHub Actions syntax checks.

## Owner setup required before enabling

Add the Google OIDC `[auth]` settings shown above, then add this separate section to Streamlit Secrets. Replace the placeholder with the owner's exact Google email address:

```toml
[nexora_auth]
enabled = true
allowed_emails = ["OWNER_GOOGLE_EMAIL@example.com"]
```

Do not put the email allowlist in GitHub or in app code. Add other approved people only after the owner confirms their exact email addresses. Do not enable this setting until Google OIDC credentials and the redirect URI have been tested.

## Current limitations

- The feature branch does not enable login in the deployed app by itself.
- Google credentials and the allowlist must be configured by the owner in Streamlit Secrets; ChatGPT cannot safely create or insert these private credentials.
- This is an authentication gate and a basic email allowlist, not full role-based authorization or multi-tenant isolation.
- Supabase RLS is unchanged. Do not use real customer/bank data or call the app production-ready until server-side role checks, tenant isolation, and institutional security review are completed.
- No Supabase policies, API keys, webhook secrets, Gmail credentials, or existing integrations were changed.
