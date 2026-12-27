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



def detect_manual_risk_signals(event_text: str) -> tuple[list[str], str, list[str]]:
    """Conservative text triage; ignores explicitly negated credential requests."""
    text = (event_text or "").lower()

    credential = r"(?:one[- ]time password|verification code|security code|otp|password|passcode|pin|furaha sirta(?: ah)?|lambarka sirta(?: ah)?|koodhka xaqiijinta)"
    # Remove clear English and Somali denials before checking for credential requests.
    negation = re.compile(
        r"\b(?:does not|doesn't|do not|don't|did not|didn't|never|without|not)\s+"
        r"(?:explicitly\s+)?(?:ask(?:s|ed|ing)?(?:\s+me)?\s+for|"
        r"request(?:s|ed|ing)?|require(?:s|d)?|need(?:s|ed)?)\s+"
        r"(?:(?:my|your|the)\s+)?"
        + credential
        + r"(?:[-'](?:kayga|kaaga|kiisa|keeda))?"
        + r"(?:\s*(?:,|and|or)\s*(?:(?:my|your|the)\s+)?"
        + credential
        + r"(?:[-'](?:kayga|kaaga|kiisa|keeda))?)*\b|"
        r"\bma\s+(?:codsan\w*|weydiin\w*|dalban\w*)\s+"
        + credential
        + r"(?:[-'](?:kayga|kaaga|kiisa|keeda))?"
        + r"(?:\s*(?:,|iyo|ama|or)\s*"
        + credential
        + r"(?:[-'](?:kayga|kaaga|kiisa|keeda))?)*\b",
        re.IGNORECASE,
    )
    active_text = negation.sub(" ", text)

    somali_account_threat = bool(re.search(
        r"\b(?:akoon|akoont)\w*.{0,55}\b(?:xir\w*|xidh\w*)\b|"
        r"\b(?:xir\w*|xidh\w*).{0,45}\b(?:akoon|akoont)\w*\b",
        active_text,
        re.IGNORECASE,
    ))
    somali_link_pressure = bool(re.search(
        r"\b(?:guji\w*|riix\w*).{0,30}\blink\w*\b|"
        r"\blink\w*.{0,30}\b(?:guji\w*|riix\w*)\b",
        active_text,
        re.IGNORECASE,
    ))
    account_closure_link_data_pressure = (
        bool(re.search(
            r"\b(?:account|bank account)\b.{0,60}\b(?:close|closed|closing|closure|suspend|suspended|blocked)\w*\b|"
            r"\b(?:close|closed|closing|closure|suspend|suspended|blocked)\w*.{0,60}\b(?:account|bank account)\b",
            active_text,
            re.IGNORECASE,
        ))
        and bool(re.search(
            r"\b(?:click(?:ing)?|open(?:ing)?|follow(?:ing)?|tap(?:ping)?)\b.{0,35}\blink\b|"
            r"\blink\b.{0,35}\b(?:click(?:ing)?|open(?:ing)?|follow(?:ing)?|tap(?:ping)?)\b",
            active_text,
            re.IGNORECASE,
        ))
        and bool(re.search(
            r"\b(?:enter(?:ing)?|submit(?:ting)?|provide|providing|share|sharing|type|typing|"
            r"geli(?:n)?|gelin|qor(?:aya)?|buuxi(?:n)?)\b.{0,55}\b"
            r"(?:my\s+|your\s+|personal\s+)?(?:data|details|information|info|xog\w*|faahfaahin\w*)\b",
            active_text,
            re.IGNORECASE,
        ))
    )

    credential_request = re.search(
        r"\b(?:ask(?:s|ed|ing)?(?:\s+me)?\s+for|request(?:s|ed|ing)?|"
        r"enter|provide|share|send|type|submit|reveal|confirm|"
        r"codsan(?:ayaa|aysaa|ay|a)?|weydiin(?:ayaa|aysaa|ay|a)?|"
        r"geli(?:yaa|aysaa|ay|a)?|gelin(?:ayaa|aysaa)?|qor(?:ayaa|aysaa|ay|a)?)\b"
        r"[\s\S]{0,100}\b" + credential + r"\b",
        active_text,
        re.IGNORECASE,
    )

    rules = [
        ("Credential or OTP request", bool(credential_request)),
        ("Urgent payment pressure", bool(re.search(
            r"\b(?:urgent payment|send money now|immediately transfer|"
            r"transfer now|pay immediately|degdeg lacag)\b", active_text
        ))),
        ("Unknown transaction", bool(re.search(
            r"\b(?:unknown transaction|unauthorized transaction|"
            r"unauthorised transaction|transaction i did not make|"
            r"lacag aanan dirin)\b", active_text
        ))),
        ("Impersonation / phishing", bool(re.search(
            r"\b(?:click this link|click this unknown link|unknown link|suspicious link|account suspended|account will be closed|account is closed|account closure|close your account|account deactivated|account blocked|verify your account|"
            r"bank security team|phishing|pretending to be your bank|"
            r"guji(?:yo)? link|xaqiiji akoon(?:kaaga)?|iska dhigaya bangiga)\b", active_text
        ) or (somali_account_threat and somali_link_pressure)
          or account_closure_link_data_pressure)),
        ("Bank-detail change request", bool(re.search(
            r"\b(?:update|change|confirm|replace|verify)\s+(?:my\s+|your\s+|the\s+)?"
            r"(?:bank|banking|account|payment)\s+(?:account\s+)?details\b|"
            r"\bnew bank account details\b|"
            r"\b(?:cusboonaysii\w*|beddel\w*|xaqiiji\w*)\b.{0,45}"
            r"\b(?:faahfaahin\w*|xog\w*)\b.{0,25}\b(?:bang\w*|akoon\w*|lacag\w*)\b",
            active_text
        ))),
    ]
    hits = [label for label, matched in rules if matched]
    reasons = []
    if credential_request:
        reasons.append("The message appears to ask someone to provide or enter an authentication secret.")
    if "Bank-detail change request" in hits:
        reasons.append("It refers to changing or confirming bank/payment details; verify independently using a known official contact.")
    if "Impersonation / phishing" in hits:
        reasons.append("It contains language commonly used in account-verification or impersonation messages.")
    if account_closure_link_data_pressure:
        reasons.append("It combines an account-closure threat with a link and a request to enter personal information.")
    if "Unknown transaction" in hits:
        reasons.append("It describes a transaction the account holder may not recognize.")
    if "Urgent payment pressure" in hits:
        reasons.append("It pressures the recipient to make a payment or transfer quickly.")

    high_labels = {
        "Credential or OTP request",
        "Urgent payment pressure",
        "Unknown transaction",
        "Impersonation / phishing",
    }
    risk_level = "HIGH" if any(label in high_labels for label in hits) else ("MEDIUM" if hits else "LOW")
    return hits, risk_level, reasons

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
            hits, risk_level, reasons = detect_manual_risk_signals(event_text)
            if not event_text.strip():
                st.warning("Enter an event description first.")
            elif hits:
                if risk_level == "HIGH":
                    st.error("HIGH RISK INDICATORS — send for authorized review.")
                else:
                    st.warning("MEDIUM RISK INDICATORS — verify through an official channel.")
                st.markdown(f"**Triage level: {risk_level}**")
                st.markdown("**Indicators found**")
                for hit in hits:
                    st.write(f"• {hit}")
                if reasons:
                    st.caption("Why it was flagged: " + " ".join(reasons))
            else:
                st.success("No configured risk indicators matched.")
                st.caption("This does not prove the message or event is safe.")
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
