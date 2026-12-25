# Nexora AI deployment setup

This guide describes the current Streamlit Secrets used by the app. Configure credentials only in the Streamlit app's Secrets manager. Never commit secrets to GitHub or paste them into chat.

## 1. Supabase database

1. Open the Nexora AI Supabase project.
2. Open **SQL Editor**.
3. Review the repository file `supabase_nexora_setup.sql` and run the required table setup SQL only after confirming it matches the project's current schema and policies.
4. In Streamlit Secrets, configure:
   - `SUPABASE_URL`: the project's HTTPS URL.
   - `SUPABASE_ANON_KEY`: the project's publishable/anon key.
   - `SUPABASE_SECRET_KEY`: a server-side secret key, only if private ticket/audit reads and ticket delivery-status updates are required.

The app uses the anon/publishable key for narrowly policy-controlled INSERT operations on support tickets and audit logs. The server-side secret key is used for private ticket/audit reads and delivery-status updates. Never expose the server-side key in browser code, logs, app.py, GitHub, or chat.

Keep Row Level Security enabled. Do not add broad public SELECT, UPDATE, or DELETE policies for the anon role. In particular, do not loosen the existing anon INSERT-only restriction on `nexora_tickets` to make dashboard reads work. Configure private reads through the server-side secret key.

## 2. Gmail alerts (optional)

Use a Google **App Password**, not the normal Gmail password. Google requires 2-Step Verification to be enabled before an App Password can be created.

Add these values to Streamlit app Secrets:

- `SMTP_EMAIL`: the Gmail address used to send alerts.
- `SMTP_APP_PASSWORD`: the Google App Password.
- `SUPPORT_ALERT_TO`: destination inbox; if omitted, the app uses its configured default.

The app attempts to send an alert after a new ticket record is saved. A successful email means the configured destination inbox accepted the message; it does not prove a bank team or human agent received or answered it. If Gmail is not configured or sending fails, the ticket should remain saved and the delivery status should show the failure when status updates are configured.

## 3. Support webhook (optional)

- Configure `SUPPORT_WEBHOOK_URL` only with an institution-approved HTTPS endpoint.
- Test it with the app's clearly marked no-customer-data integration test before relying on it.
- A successful HTTP response confirms endpoint acceptance only; it does not prove a human has reviewed the ticket.
- The receiving service should authenticate requests, validate event contents, prevent replay/duplicate processing, and protect customer data.

## 4. Authentication readiness

The app does not currently enforce end-user login and application roles in its main workflow. Do not use it with real customer records or institutional confidential information until an approved identity provider, authorization rules, and tenant isolation have been implemented and tested.

Streamlit supports OpenID Connect through `st.login()` and `st.user`, but authentication alone does not implement authorization. See:
https://docs.streamlit.io/develop/concepts/connections/authentication

## 5. Important boundaries

- A ticket ID means a record was created; it does not mean a bank action occurred.
- A configured webhook or Gmail destination is not the same as a confirmed human response.
- Do not use the current MVP for live balances, transactions, card blocking, money movement, or automated credit decisions.
- Never paste API keys, service-role keys, or App Passwords into chat, app.py, or GitHub.
