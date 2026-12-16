import base64
import datetime as dt
import os
import re
import requests
import streamlit as st

from google import genai
from google.genai import types

try:
    from supabase import create_client
except ImportError:
    create_client = None


# ==========================================
# PAGE CONFIG
# ==========================================
st.set_page_config(
    page_title="Nexora AI | Enterprise Platform",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# ==========================================
# SECRETS & CONFIGURATION
# ==========================================
def get_secret(name, default=""):
    try:
        val = st.secrets.get(name, default)
        return str(val).strip() if val else default
    except Exception:
        return os.getenv(name, default).strip()


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")
if "3.8" in GEMINI_MODEL:
    GEMINI_MODEL = "gemini-2.5-flash"

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_ANON_KEY = get_secret("SUPABASE_ANON_KEY")
EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = get_secret("EBAY_ENV", "SANDBOX").upper()
EBAY_MARKETPLACE_ID = get_secret("EBAY_MARKETPLACE_ID", "EBAY_US")


# ==========================================
# CONNECTIONS
# ==========================================
@st.cache_resource
def connect_gemini(api_key):
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


@st.cache_resource
def connect_supabase(url, key):
    if not url or not key or create_client is None:
        return None
    try:
        return create_client(url, key)
    except Exception:
        return None


gemini_client = connect_gemini(GEMINI_API_KEY)
supabase_client = connect_supabase(SUPABASE_URL, SUPABASE_ANON_KEY)


# ==========================================
# SESSION STATE
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = []
if "company_name" not in st.session_state:
    st.session_state.company_name = "Nexora Enterprise"
if "company_context" not in st.session_state:
    st.session_state.company_context = (
        "Nexora AI delivers executive-grade bilingual customer support, "
        "automated order intelligence, and live global product discovery."
    )
if "local_logs" not in st.session_state:
    st.session_state.local_logs = []
if "quick_prompt" not in st.session_state:
    st.session_state.quick_prompt = ""


# ==========================================
# DATABASE LOGGING
# ==========================================
def save_interaction(question, answer):
    record = {
        "company_name": st.session_state.company_name,
        "user_query": question,
        "ai_response": answer
    }
    st.session_state.local_logs.append({
        "time": dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S UTC"),
        **record
    })
    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert(record).execute()
        except Exception as err:
            st.session_state["db_error"] = str(err)


# ==========================================
# EBAY COMMERCE ENGINE
# ==========================================
def ebay_api_base():
    return "https://ebay.com" if EBAY_ENV == "PRODUCTION" else "https://ebay.com"


@st.cache_data(ttl=300, show_spinner=False)
def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        return None
    creds = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    try:
        res = requests.post(
            f"{ebay_api_base()}/identity/v1/oauth2/token",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"},
            data={"grant_type": "client_credentials", "scope": "https://ebay.com"},
            timeout=8
        )
        res.raise_for_status()
        return res.json().get("access_token")
    except Exception:
        return None


def search_ebay_listings(query, limit=6):
    token = get_ebay_access_token()
    if not token:
        return []
    try:
        res = requests.get(
            f"{ebay_api_base()}/buy/browse/v1/item_summary/search",
            headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACE_ID},
            params={"q": query, "limit": limit},
            timeout=8
        )
        res.raise_for_status()
        return res.json().get("itemSummaries", [])
    except Exception:
        return []


def clean_search_query(question):
    q = re.sub(
        r"(?i)\b(show me|find|search for|buy|price of|how much is|raadi|ii raadi|imisa|qiimaha|waxaan rabaa)\b",
        "",
        question
    )
    return q.strip(" ?!.,") or question.strip()


def looks_like_product_search(question):
    keywords = [
        "iphone", "samsung", "laptop", "computer", "phone", "mobile", "camera",
        "headphones", "watch", "price", "buy", "product", "macbook", "ipad",
        "qiime", "qiimaha", "imisa", "telefoon", "alaab", "raadi", "iibso"
    ]
    return any(w in question.lower() for w in keywords)


def make_product_context(products):
    if not products:
        return ""
    lines = []
    for p in products:
        price = p.get("price", {})
        lines.append(f"- {p.get('title', 'Item')} | {price.get('value', 'N/A')} {price.get('currency', '')}")
    return "\n".join(lines)


# ==========================================
# GEMINI AI ENGINE
# ==========================================
def ask_gemini(question, product_context=""):
    if not gemini_client:
        return "⚠️ Gemini API Key is missing. Please add `GEMINI_API_KEY` in Streamlit Secrets."

    system_prompt = f"""
You are Nexora AI, an enterprise-grade customer support and commerce intelligence assistant.
Client Organization: {st.session_state.company_name}
Organization Profile: {st.session_state.company_context}

Directives:
- Respond in the exact language used by the user (Somali or English).
- Be concise, authoritative, and helpful (1-3 crisp sentences).
- Never fabricate prices or stock availability.
- If live product data is provided below, summarize the best options clearly.

Live Marketplace Feed:
{product_context if product_context else "No live marketplace query triggered."}
"""
    history = []
    for msg in st.session_state.messages[-8:]:
        role = "user" if msg["role"] == "user" else "model"
        history.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))

    try:
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=history,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.3,
                max_output_tokens=400
            )
        )
        return response.text or "I could not generate a response."
    except Exception as e:
        return f"⚠️ AI Engine Error: {str(e)}"


# ==========================================
# EXECUTIVE ENTERPRISE DESIGN (CSS)
# ==========================================
st.markdown("""
<style>
@import url('https://googleapis.com');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', sans-serif;
}

.stApp {
    background: radial-gradient(circle at 15% 10%, #102a4c 0%, #060e1a 45%, #030711 100%);
    color: #f8fafc;
}

/* Top Executive Banner */
.nx-banner {
    background: linear-gradient(135deg, rgba(17, 38, 68, 0.9) 0%, rgba(9, 20, 38, 0.95) 100%);
    border: 1px solid rgba(56, 189, 248, 0.3);
    border-radius: 20px;
    padding: 28px 32px;
    margin-bottom: 22px;
    box-shadow: 0 20px 40px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.1);
}

.nx-tag {
    display: inline-block;
    background: linear-gradient(90deg, rgba(56, 189, 248, 0.2), rgba(129, 140, 248, 0.2));
    border: 1px solid rgba(56, 189, 248, 0.4);
    color: #7dd3fc;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.5px;
    padding: 5px 14px;
    border-radius: 999px;
    margin-bottom: 12px;
}

.nx-title {
    font-size: 36px;
    font-weight: 800;
    background: linear-gradient(90deg, #ffffff 0%, #bae6fd 50%, #38bdf8 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0;
    letter-spacing: -0.5px;
}

.nx-sub {
    color: #94a3b8;
    font-size: 15px;
    margin-top: 6px;
}

/* Metric Status Cards */
.nx-card {
    background: rgba(13, 27, 48, 0.75);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 14px;
    padding: 16px 20px;
    backdrop-filter: blur(10px);
}

.nx-card-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: #94a3b8;
    font-weight: 600;
}

.nx-card-val {
    font-size: 16px;
    font-weight: 700;
    color: #f8fafc;
    margin-top: 4px;
}

/* Action Buttons */
.stButton button {
    border-radius: 12px;
    border: 1px solid rgba(56, 189, 248, 0.3);
    background: linear-gradient(180deg, rgba(20, 41, 72, 0.9) 0%, rgba(12, 26, 48, 0.95) 100%);
    color: #e2e8f0;
    font-weight: 600;
    padding: 10px 16px;
    transition: all 0.2s ease;
}

.stButton button:hover {
    border-color: #38bdf8;
    color: #ffffff;
    box-shadow: 0 0 18px rgba(56, 189, 248, 0.25);
    transform: translateY(-1px);
}

/* Chat Bubbles */
[data-testid="stChatMessage"] {
    background: rgba(15, 29, 52, 0.8);
    border: 1px solid rgba(56, 189, 248, 0.15);
    border-radius: 16px;
    padding: 16px 20px;
    margin-bottom: 12px;
}

/* Product Showcase */
.prod-box {
    background: rgba(9, 19, 36, 0.95);
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 16px;
    padding: 14px;
