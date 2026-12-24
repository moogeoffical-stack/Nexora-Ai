# Nexora AI deployment setup

This branch adds persistent support tickets and direct Gmail ticket alerts.

## 1. Supabase database

1. Open the Nexora AI Supabase project.
2. Open **SQL Editor**.
3. Open the repository file `supabase_nexora_setup.sql`, copy its SQL, paste it into SQL Editor, and run it.
4. In Streamlit Secrets, configure the Supabase project URL and a server-side Supabase secret key. Do not put the secret key in app.py or GitHub.

The app uses the server-side key only from Streamlit Secrets for private ticket reads, inserts, and status updates. Keep the table's RLS enabled and do not create public read policies.

## 2. Gmail alerts

Use a Google **App Password**, not the normal Gmail password. Google requires 2-Step Verification to be enabled before an App Password can be created.

Add these values to Streamlit app Secrets:

- `SMTP_EMAIL`: the Gmail address used to send alerts.
- `SMTP_APP_PASSWORD`: the Google App Password (16 characters; spaces are okay).
- `SUPPORT_ALERT_TO`: destination inbox; defaults to `anexora046@gmail.com`.

The app sends one alert only after a new ticket ID is inserted into the Supabase table. A duplicate ticket ID is ignored. If Gmail is not configured or sending fails, the ticket remains saved and its email status is marked failed.

## 3. Important boundaries

- A Gmail alert to the configured Nexora inbox is not the same as notifying a bank or human support team.
- Human handoff remains unconfigured unless the organization supplies and approves a real HTTPS support endpoint.
- Never paste API keys or App Passwords into chat, app.py, or GitHub.
