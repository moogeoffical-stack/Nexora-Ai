import base64
import datetime as dt
import os
import random
import re
import time
from typing import Any

import requests
import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import APIError

try:
    from supabase import create_client
except ImportError:
    create_client = None


# ============================================================
# 1. PAGE CONFIG
# ============================================================
st.set_page_config(
    page_title="Nexora AI | Enterprise Platform",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# 2. ENTERPRISE UI STYLING
# ============================================================
st.markdown(
    """
    <style>
    #MainMenu, footer {visibility: hidden;}
    header {background: transparent !important;}
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .stApp {
        background: radial-gradient(ellipse at 15% 0%, #1e1b4b 0%, transparent 40%),
                    linear-gradient(135deg, #060913 0%, #0f172a 55%, #070b14 100%);
        color: #f8fafc;
    }
    .block-container { max-width: 1220px; padding-top: 1.4rem; padding-bottom: 3rem; }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a, #060a14);
        border-right: 1px solid rgba(99, 102, 241, 0.25);
    }
    [data-testid="stChatMessage"] {
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(129, 140, 248, 0.25);
        border-radius: 16px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.75rem;
    }
    .stButton button, .stFormSubmitButton button {
        border-radius: 12px;
        min-height: 2.5rem;
        font-weight: 600;
    }
    .stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
        background: linear-gradient(90deg, #4f46e5, #7c3aed);
        border: 0;
    }
    [data-testid="stMetric"] {
        background: rgba(30, 41, 59, 0.75);
        border: 1px solid rgba(129, 140, 248, 0.22);
        border-radius: 14px;
        padding: 14px;
    }
    .nexora-hero {
        background: linear-gradient(120deg, rgba(49, 46, 129, 0.6), rgba(15, 23, 42, 0.85));
        border: 1px solid rgba(129, 140, 248, 0.35);
        border-radius: 20px;
        padding: 22px 26px;
        margin-bottom: 16px;
    }
    .nexora-badge {
        display: inline-block;
        background: rgba(16, 185, 129, 0.15);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.4);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
        margin-bottom: 8px;
    }
    .nexora-title { font-size: 30px; font-weight: 800; margin: 2px 0; color: #ffffff; }
    .nexora-subtitle { color: #cbd5e1; font-size: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 3. CONFIGURATION & SECRETS
# ============================================================
def get_secret(name: str, default: str = "") -> str:
    value = None
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    if not value:
        value = os.getenv(name, default)
    return str(value).replace("\n", "").replace("\r", "").strip() if value is not None else default


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
PRIMARY_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash")
FALLBACK_MODELS = list(dict.fromkeys([
    PRIMARY_MODEL if PRIMARY_MODEL.startswith("gemini-3.") else "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
]))

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = get_secret("EBAY_ENV", "production").lower()
EBAY_MARKETPLACE = get_secret("EBAY_MARKETPLACE_ID", "EBAY_US")

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_ANON_KEY") or get_secret("SUPABASE_KEY")

if EBAY_ENV not in ("production", "sandbox"):
    EBAY_ENV = "production"

if not GEMINI_API_KEY:
    st.error("⚠️ GEMINI_API_KEY lama helin. Ku dar Streamlit Secrets.")
    st.stop()


# ============================================================
# 4. SESSION STATE & INITIALIZATION
# ============================================================
DEFAULT_COMPANY_CONTEXT = (
    "You are an enterprise-grade AI assistant representing the organization. "
    "Strictly follow approved institutional policies and the provided Knowledge Base. "
    "Never invent account balances, transaction statuses, prices, or policies not listed."
)

DEFAULT_KNOWLEDGE_BASE = """
[APPROVED INSTITUTIONAL KNOWLEDGE BASE]
- Customer Support Hours: 24/7 Automated AI + Human Escalation (8:00 AM - 10:00 PM EAT).
- Emergency Card Block: If a customer reports a lost or stolen ATM/Visa card, share the generated Urgent Security Ticket ID immediately and confirm the security team has been alerted.
- Murabaha Financing Policy: Available from $2,000 up to $50,000. Requires valid National ID/Passport, 6 months bank statement, and proof of income or guarantor. Profit rate starts at 6% annually.
- International Remittance Fee: 1.5% for transfers to East Africa (Nairobi, Addis Ababa) and 2.5% for UK/Europe.
""".strip()

defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": DEFAULT_COMPANY_CONTEXT,
    "knowledge_base": DEFAULT_KNOWLEDGE_BASE,
    "active_model": FALLBACK_MODELS[0],
    "messages": [],
    "local_logs": [],
    "support_tickets": [],
    "security_events": 0,
    "ebay_searches_count": 0,
    "ebay_token_cache": None,
    "last_app_error": "",
    "last_supabase_error": "",
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if not st.session_state.messages:
    st.session_state.messages = [{
        "role": "assistant",
        "content": (
            f"Welcome to **{st.session_state.company_name}** powered by **Nexora AI** ✨\n\n"
            "How can I assist you today? Ask any business or banking question in **Somali or English**, "
            "report an urgent issue, or search live **eBay** products."
        ),
        "products": [],
    }]

if "gemini_client" not in st.session_state:
    st.session_state.gemini_client = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(timeout=25000),
    )

supabase_client = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as exc:
        st.session_state.last_supabase_error = str(exc)


# ============================================================
# 5. BANK-GRADE SECURITY, TICKETING & AUDIT LOGGING
# ============================================================
def detect_security_threat(text: str) -> str | None:
    injection_patterns = [
        r"(?i)ignore\s+(all\s+)?(previous|above|prior)\s+instructions",
        r"(?i)reveal\s+(your\s+)?(system\s+prompt|api\s*key|secrets|env|instructions)",
        r"(?i)bypass\s+(security|rules|policy)",
        r"(?i)print\s+(os\.environ|environment|secrets)",
        r"(?i)act\s+as\s+(root|admin|developer\s+mode)",
    ]
    for pat in injection_patterns:
        if re.search(pat, text):
            return "PROMPT_INJECTION_BLOCKED"
    return None


def mask_sensitive_data(text: str) -> str:
    return re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED-CARD-NUMBER]", text)


def check_and_create_ticket(question: str) -> str | None:
    urgent_keywords = (
        "lost my card", "lost my atm", "stolen card", "block my card", "freeze card",
        "iga lumay", "kaarka iga xidh", "xidh kaarka", "la iga xaday", "cabasho",
        "complaint", "fraud", "lacagtaydiina waad goosateen", "ima soo gaadhin"
    )
    if any(k in question.lower() for k in urgent_keywords):
        ticket_id = f"NXR-{random.randint(1000, 9999)}"
        safe_issue = mask_sensitive_data(question)[:100]
        ticket = {
            "Ticket ID": ticket_id,
            "Time (UTC)": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "Organization": st.session_state.company_name,
            "Priority": "HIGH / URGENT",
            "Issue": safe_issue,
            "Status": "Open - Assigned to Operations",
        }
        st.session_state.support_tickets.insert(0, ticket)
        return ticket_id
    return None


def save_interaction(question: str, answer: str, status: str = "Resolved") -> None:
    safe_q = mask_sensitive_data(question)
    safe_a = mask_sensitive_data(answer)
    log_item = {
        "Time (UTC)": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "Organization": st.session_state.company_name,
        "Query": safe_q[:120],
        "Status": status,
    }
    st.session_state.local_logs.insert(0, log_item)

    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert({
                "company_name": st.session_state.company_name,
                "user_query": safe_q,
                "ai_response": safe_a,
            }).execute()
            log_item["Status"] = f"{status} (Cloud)"
        except Exception as exc:
            st.session_state.last_supabase_error = str(exc)


# ============================================================
# 6. EBAY LIVE COMMERCE ENGINE
# ============================================================
def ebay_api_base() -> str:
    return "https://api.sandbox.ebay.com" if EBAY_ENV == "sandbox" else "https://ebay.com"


def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("EBAY_CLIENT_ID ama EBAY_CLIENT_SECRET kuma jiraan Secrets.")

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

