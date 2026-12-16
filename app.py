import base64
import datetime
import os
import time
import requests
import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import APIError

try:
    from supabase import create_client
except ImportError:
    create_client = None

st.set_page_config(
    page_title="Nexora AI | Enterprise Intelligence Platform",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enterprise Glassmorphism & Corporate UI Styling
st.markdown("""
<style>
@import url('https://googleapis.com');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

#MainMenu, footer {visibility: hidden;}
header {background: transparent !important;}

.stApp {
    background: radial-gradient(circle at top right, #1e1b4b 0%, #090d16 48%, #04060b 100%);
    color: #f8fafc;
}

.block-container {
    padding-top: 1.4rem !important;
    max-width: 960px !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: rgba(15, 23, 42, 0.9) !important;
    backdrop-filter: blur(18px);
    border-right: 1px solid rgba(99, 102, 241, 0.22);
}

.sidebar-brand {
    padding: 0.8rem 0.4rem 1.1rem 0.4rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.15);
    margin-bottom: 1rem;
}

.sidebar-title {
    font-size: 1.4rem;
    font-weight: 700;
    background: linear-gradient(90deg, #818cf8, #c084fc);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.sidebar-badge {
    display: inline-block;
    margin-top: 0.3rem;
    font-size: 0.7rem;
    font-weight: 600;
    color: #a5b4fc;
    background: rgba(99, 102, 241, 0.16);
    border: 1px solid rgba(99, 102, 241, 0.35);
    padding: 0.18rem 0.55rem;
    border-radius: 6px;
    letter-spacing: 0.04em;
}

/* Hero Banner */
.nexora-header {
    background: linear-gradient(135deg, rgba(30, 27, 75, 0.88) 0%, rgba(15, 23, 42, 0.92) 100%);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(129, 140, 248, 0.32);
    box-shadow: 0 12px 32px -10px rgba(79, 70, 229, 0.38);
    border-radius: 20px;
    padding: 1.5rem 1.9rem;
    margin-bottom: 1.4rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.nexora-title {
    font-size: 1.7rem;
    font-weight: 700;
    color: #ffffff;
    letter-spacing: -0.02em;
    margin: 0;
}

.nexora-subtitle {
    color: #cbd5e1;
    font-size: 0.9rem;
    margin-top: 0.3rem;
}

.status-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(16, 185, 129, 0.12);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.4);
    padding: 0.4rem 0.95rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
}

.pulse-dot {
    width: 8px;
    height: 8px;
    background-color: #10b981;
    border-radius: 50%;
    box-shadow: 0 0 8px #10b981;
}

/* KPI Metric Cards */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
}

.kpi-card {
    background: rgba(30, 41, 59, 0.52);
    border: 1px solid rgba(129, 140, 248, 0.25);
    border-radius: 16px;
    padding: 1.2rem 1.4rem;
}

.kpi-label {
    color: #94a3b8;
    font-size: 0.8rem;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

.kpi-value {
    color: #ffffff;
    font-size: 1.75rem;
    font-weight: 700;
    margin-top: 0.3rem;
}

.kpi-sub {
    color: #34d399;
    font-size: 0.76rem;
    margin-top: 0.25rem;
}

/* Feature Cards */
.feature-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 1rem;
    margin: 1.1rem 0 1.5rem 0;
}

.feature-card {
    background: rgba(30, 41, 59, 0.45);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-radius: 16px;
    padding: 1.2rem;
    transition: transform 0.2s ease, border-color 0.2s ease;
}

.feature-card:hover {
    transform: translateY(-3px);
    border-color: rgba(129, 140, 248, 0.5);
}

.feature-icon {font-size: 1.35rem; margin-bottom: 0.5rem;}
.feature-title {color: #f1f5f9; font-weight: 600; font-size: 0.96rem; margin-bottom: 0.3rem;}
.feature-desc {color: #94a3b8; font-size: 0.82rem; line-height: 1.45;}

/* Chat Styling */
[data-testid="stChatMessage"] {
    background: rgba(15, 23, 42, 0.72);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 16px;
    padding: 1.1rem 1.35rem;
    margin-bottom: 0.8rem;
}

[data-testid="stChatMessage"] img {
    max-width: 190px !important;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    margin-top: 8px;
}

div.stButton > button {
    background: rgba(99, 102, 241, 0.15);
    color: #c7d2fe;
    border: 1px solid rgba(99, 102, 241, 0.35);
    border-radius: 10px;
    font-size: 0.83rem;
    font-weight: 500;
    padding: 0.45rem 0.9rem;
    transition: all 0.2s ease;
}

div.stButton > button:hover {
    background: rgba(99, 102, 241, 0.32);
    border-color: #818cf8;
    color: #ffffff;
}
</style>
""", unsafe_allow_html=True)

def get_secret(name, default=None):
    try:
        val = st.secrets.get(name)
        if val:
            return str(val).replace("\n", "").replace("\r", "").strip()
    except Exception:
        pass
    val = os.getenv(name, default)
    return str(val).replace("\n", "").replace("\r", "").strip() if val else default

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash"]

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID", "")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET", "")
EBAY_ENV = (get_secret("EBAY_ENV", "production") or "production").lower()

SUPABASE_URL = get_secret("SUPABASE_URL", "")
SUPABASE_KEY = get_secret("SUPABASE_KEY", "")

if not GEMINI_API_KEY:
    st.error("⚠️ Please add GEMINI_API_KEY in Render Environment Variables or Streamlit Secrets.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(timeout=45000),
    )

# Optional Supabase Connection
supabase_client = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception:
        supabase_client = None

# Session State Initialization
if "company_name" not in st.session_state:
    st.session_state.company_name = "Nexora Enterprise"
if "company_context" not in st.session_state:
    st.session_state.company_context = "We provide 24/7 enterprise AI support, global product sourcing, and instant customer resolution."
if "ebay_searches_count" not in st.session_state:
    st.session_state.ebay_searches_count = 0
if "local_logs" not in st.session_state:
    st.session_state.local_logs = []

def get_welcome_msg():
    return (
        f"Welcome to **{st.session_state.company_name}** powered by **Nexora AI** ✨\n\n"
        "How can I assist your business today? Ask any customer support question in **Somali or English**, "
        "or request live **eBay marketplace pricing & inventory**."
    )

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]

def log_interaction(query_text, response_text):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.session_state.local_logs.insert(0, {
        "Time": timestamp,
        "Company": st.session_state.company_name,
        "Customer Query": query_text[:90] + ("..." if len(query_text) > 90 else ""),
        "Status": "Resolved"
    })
    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert({
                "company_name": st.session_state.company_name,
                "user_query": query_text,
                "ai_response": response_text
            }).execute()
        except Exception:
            pass

def _ebay_hosts():
    domain = ".".join(["api", "ebay", "com"])
    sandbox_domain = ".".join(["api", "sandbox", "ebay", "com"])
    prod_host = "https://" + domain
    sandbox_host = "https://" + sandbox_domain
    scope = prod_host + "/oauth/api_scope"
    return (sandbox_host, scope) if EBAY_ENV == "sandbox" else (prod_host, scope)

def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET.")
    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]
    api_host, scope = _ebay_hosts()
    auth = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    resp = requests.post(
        f"{api_host}/identity/v1/oauth2/token",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {auth}"},
        data={"grant_type": "client_credentials", "scope": scope},
        timeout=15,
    )
    if not resp.ok:
        raise RuntimeError(f"Token Error ({resp.status_code}): {resp.text}")
    data = resp.json()
    st.session_state["ebay_token_cache"] = {
        "access_token": data["access_token"],
        "expires_at": time.time() + int(data.get("expires_in", 7200)) - 60,
    }
    return data["access_token"]

def search_ebay_listings(query: str, limit: int = 3) -> str:
    """Search live eBay product listings by keyword."""
    st.session_state.ebay_searches_count += 1
    try:
        token = get_ebay_access_token()
        api_host, _ = _ebay_hosts()
        resp = requests.get(
            f"{api_host}/buy/browse/v1/item_summary/search",
            headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
            params={"q": query, "limit": min(max(limit, 1), 10)},
            timeout=15,
        )
        if not resp.ok:
            return f"EBAY_API_ERROR ({resp.status_code}): {resp.text}"
        items = resp.json().get("itemSummaries", [])
