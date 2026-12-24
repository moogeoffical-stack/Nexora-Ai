"""Nexora AI Strategic Intelligence Center.

These are bounded MVP tools using only user-entered text, approved KB content,
and current Streamlit-session records. They do not access live bank systems.
"""
from collections import Counter
from datetime import datetime, timezone
import re


def _category_for_text(value: str) -> str:
    text = (value or "").lower()
    groups = {
        "Cards": ("card", "atm", "kaarka", "بطاقة"),
        "Transfers": ("transfer", "remittance", "xawaalad", "diris", "تحويل"),
        "Accounts": ("account", "balance", "akoont", "حساب"),
        "Fraud / Security": ("fraud", "scam", "unauthorized", "suspicious", "phishing", "احتيال"),
        "Financing": ("murabaha", "financing", "loan", "maalgelin", "تمويل"),
    }
    for category, terms in groups.items():
        if any(term in text for term in terms):
            return category
    return "General Support"


def render_intelligence_center(
    st,
    session_state,
    knowledge_base: str,
    supabase_configured: bool,
    webhook_configured: bool,
    gmail_configured: bool,
) -> None:
    st.markdown("## ✨ Strategic Intelligence Center")
    st.caption(
        "Six practical MVP workspaces. Each tool is limited to approved information "
        "and data available in this app session; live institutional integrations are not assumed."
    )

    agent_tab, fraud_tab, banking_tab, customer_tab, compliance_tab, forecast_tab = st.tabs([
        "🤖 AI Agents",
        "🛡️ Fraud & Cybersecurity",
        "🏦 Banking Intelligence",
        "👥 Customer Intelligence",
        "⚖️ Compliance & Governance",
        "📈 Predictive Analytics",
    ])

    with agent_tab:
        st.markdown("### Approved Workflow Agent Builder")
        st.caption("Creates a controlled workflow plan. It does not execute external actions or contact staff.")
        workflow = st.selectbox(
            "Choose a workflow",
            [
                "Customer support request",
                "Lost or stolen card guidance",
                "Suspected transaction review",
                "Knowledge-base answer review",
            ],
            key="nexora_agent_workflow",
        )
        task_context = st.text_area(
            "Describe the task (do not enter passwords, PINs, or full card numbers)",
            key="nexora_agent_context",
            height=90,
        )
        if st.button("Build approved workflow", key="nexora_agent_build"):
            if not task_context.strip():
                st.warning("Please describe the task first.")
            else:
                st.markdown("**Workflow plan**")
                st.write("1. Classify the request and identify its urgency.")
                st.write("2. Check only the institution-approved Knowledge Base.")
                st.write("3. Prepare a response or support-ticket recommendation.")
                st.write("4. Require authorized human approval before any banking or account action.")
                st.info(
                    f"Workflow: {workflow}. This is a proposed plan only; no bank action, "
                    "transaction, or external task was executed."
                )

    with fraud_tab:
        st.markdown("### Manual Risk Signal Review")
        st.caption("Rule-based triage of text supplied here; not live fraud detection and not a finding of fraud.")
        event_text = st.text_area(
            "Describe the suspicious message or event",
            key="nexora_fraud_event",
            height=100,
        )
        if st.button("Review risk signals", key="nexora_fraud_review"):
            text = event_text.lower()
            rules = {
                "Credential or OTP request": ("otp", "one-time password", "pin", "password", "passcode"),
                "Urgent payment pressure": ("urgent payment", "send money now", "immediately transfer", "degdeg lacag"),
                "Unknown transaction": ("unknown transaction", "unauthorized", "unauthorised", "lacag aanan dirin"),
                "Impersonation / phishing": ("verify your account", "click this link", "account suspended", "phishing"),
            }
            hits = [label for label, terms in rules.items() if any(term in text for term in terms)]
            if not text.strip():
                st.warning("Enter an event description first.")
            elif hits:
                st.warning("Potential risk indicators found — send for authorized review.")
                for hit in hits:
                    st.write(f"• {hit}")
            else:
                st.info("No configured text indicators matched. This does not prove the event is safe.")
            st.caption("Do not paste real customer secrets or full payment-card details.")

    with banking_tab:
        st.markdown("### Approved Banking Knowledge")
        st.caption("Searches only the institution Knowledge Base configured in Nexora. No live balances or transactions.")
        bank_query = st.text_input("Search approved banking information", key="nexora_banking_search")
        if bank_query.strip():
            terms = [term for term in re.findall(r"[a-zA-Z0-9À-ÿ]+", bank_query.lower()) if len(term) > 2]
            matches = []
            for line in (knowledge_base or "").splitlines():
                if line.strip() and any(term in line.lower() for term in terms):
                    matches.append(line.strip())
            if matches:
                st.markdown("**Matching approved information**")
                for line in matches[:8]:
                    st.write(f"• {line}")
            else:
                st.info("No matching approved information found. Do not infer missing bank policies.")
        else:
            st.info("Enter a keyword such as card, remittance, Murabaha, or account.")

    with customer_tab:
        st.markdown("### Session-Level Customer Support Insights")
        st.caption("Aggregates masked session log descriptions only; no identity profiling or cross-session customer tracking.")
        logs = session_state.get("local_logs", [])
        if not logs:
            st.info("No session interaction records are available yet.")
        else:
            counts = Counter(_category_for_text(str(row.get("Query", ""))) for row in logs)
            metric_cols = st.columns(3)
            metric_cols[0].metric("Session interactions", len(logs))
            metric_cols[1].metric("Issue categories", len(counts))
            metric_cols[2].metric("Latest status", str(logs[0].get("Status", "Unknown"))[:24])
            st.markdown("**Requests by category**")
            st.bar_chart(dict(counts))
            st.caption("These are session-only aggregates, not a complete customer history.")

    with compliance_tab:
        st.markdown("### Operational Governance Checklist")
        st.caption("Configuration visibility only — not legal advice, certification, or a compliance audit.")
        checks = [
            ("Approved Knowledge Base has content", bool((knowledge_base or "").strip())),
            ("Supabase connection configured", supabase_configured),
            ("Support webhook configured", webhook_configured),
            ("Gmail alert credentials configured", gmail_configured),
        ]
        for label, passed in checks:
            st.write(f"{'✅' if passed else '⚪'} {label}")
        st.info(
            "Before institutional deployment, the organization must approve its policies, "
            "access model, retention rules, security testing, and applicable regulatory review."
        )

    with forecast_tab:
        st.markdown("### Support Demand Trend")
        st.caption("A descriptive session trend from available timestamps; not a trained forecasting model.")
        logs = session_state.get("local_logs", [])
        daily = Counter()
        for row in logs:
            raw_time = str(row.get("Time (UTC)", ""))
            try:
                parsed = datetime.strptime(raw_time, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                daily[parsed.strftime("%Y-%m-%d")] += 1
            except ValueError:
                continue
        if len(daily) >= 2:
            ordered = dict(sorted(daily.items()))
            st.line_chart(ordered)
            values = list(ordered.values())
            average = sum(values) / len(values)
            st.metric("Average interactions per recorded day", f"{average:.1f}")
            st.caption("Small session samples can be misleading; collect authorized historical data before operational forecasting.")
        elif daily:
            st.metric("Interactions on recorded day", sum(daily.values()))
            st.info("More days of data are needed before a trend can be shown.")
        else:
            st.info("No usable timestamped session data is available yet.")
