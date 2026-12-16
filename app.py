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

st.set_page_config(page_title="Nexora AI | Enterprise Intelligence", page_icon="✨", layout="wide")

st.markdown("""
<style>
#MainMenu, footer {visibility: hidden;}
header {background: transparent !important;}
.stApp {background: radial-gradient(circle at top right, #1e1b4b 0%, #090d16 50%, #04060b 100%); color: #f8fafc;}
.block-container {padding-top: 1.4rem !important; max-width: 940px !important;}
[data-testid="stSidebar"] {background: rgba(15, 23, 42, 0.94) !important; border-right: 1px solid rgba(99, 102, 241, 0.25);}
.nexora-header {
    background: linear-gradient(135deg, rgba(30, 27, 75, 0.92) 0%, rgba(15, 23, 42, 0.96) 100%);
    border: 1px solid rgba(129, 140, 248, 0.35);
    box-shadow: 0 12px 32px -10px rgba(79, 70, 229, 0.45);
    border-radius: 20px; padding: 1.4rem 1.8rem; margin-bottom: 1.3rem;
    display: flex; align-items: center; justify-content: space-between;
}
.nexora-title {font-size: 1.65rem; font-weight: 700; color: #ffffff; margin: 0;}
.nexora-subtitle {color: #cbd5e1; font-size: 0.88rem; margin-top: 0.25rem;}
.status-pill {
    background: rgba(16, 185, 129, 0.14); color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.45);
    padding: 0.35rem 0.9rem; border-radius: 999px; font-size: 0.78rem; font-weight: 600;
}
.kpi-grid, .feature-grid {display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0.95rem; margin: 1rem 0 1.4rem 0;}
.kpi-card, .feature-card {background: rgba(30, 41, 59, 0.52); border: 1px solid rgba(129, 140, 248, 0.25); border-radius: 16px; padding: 1.15rem;}
.kpi-label {color: #94a3b8; font-size: 0.76rem; font-weight: 600; text-transform: uppercase;}
.kpi-value {color: #ffffff; font-size: 1.7rem; font-weight: 700; margin-top: 0.25rem;}
.kpi-sub {color: #34d399; font-size: 0.75rem; margin-top: 0.2rem;}
.feature-title {color: #f1f5f9; font-weight: 600; font-size: 0.95rem; margin-bottom: 0.25rem;}
.feature-desc {color: #94a3b8; font-size: 0.81rem; line-height: 1.45;}
[data-testid="stChatMessage"] {background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(148, 163, 184, 0.18); border-radius: 16px; padding: 1rem 1.3rem; margin-bottom: 0.75rem;}
[data-testid="stChatMessage"] img {max-width: 185px !important; border-radius: 12px; margin-top: 8px;}
div.stButton > button {background: rgba(99, 102, 241, 0.16); color: #c7d2fe; border: 1px solid rgba(99, 102, 241, 0.38); border-radius: 10px; font-size: 0.82rem; padding: 0.45rem 0.9rem;}
div.stButton > button:hover {background: rgba(99, 102, 241, 0.35); border-color: #818cf8; color: #ffffff;}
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
    st.session_state.gemini = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=30000))

supabase_client = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception:
        supabase_client = None

if "company_name" not in st.session_state:
    st.session_state.company_name = "Nexora Enterprise"
if "company_context" not in st.session_state:
    st.session_state.company_context = "24/7 autonomous enterprise AI support, global eBay product sourcing, and instant customer resolution."
if "ebay_searches_count" not in st.session_state:
    st.session_state.ebay_searches_count = 0
if "local_logs" not in st.session_state:
    st.session_state.local_logs = []

def get_welcome_msg():
    return (
        f"Welcome to **{st.session_state.company_name}** powered by **Nexora AI** ✨\n\n"
        "Ask any business question in **Somali or English**, or search **live eBay marketplace prices & inventory**."
    )

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]

def log_interaction(q_text, r_text):
    st.session_state.local_logs.insert(0, {
        "Time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Company": st.session_state.company_name,
        "Query": q_text[:85] + ("..." if len(q_text) > 85 else ""),
        "Status": "Resolved"
    })
    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert({
                "company_name": st.session_state.company_name,
                "user_query": q_text,
                "ai_response": r_text
            }).execute()
        except Exception:
            pass

def _ebay_hosts():
    prod = "https://" + ".".join(["api", "ebay", "com"])
    sand = "https://" + ".".join(["api", "sandbox", "ebay", "com"])
    return (sand, prod + "/oauth/api_scope") if EBAY_ENV == "sandbox" else (prod, prod + "/oauth/api_scope")

def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET.")
    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]
    host, scope = _ebay_hosts()
    auth = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    resp = requests.post(
        f"{host}/identity/v1/oauth2/token",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {auth}"},
        data={"grant_type": "client_credentials", "scope": scope},
        timeout=12,
    )
    if not resp.ok:
        raise RuntimeError(f"Token Error ({resp.status_code}): {resp.text}")
    data = resp.json()
    st.session_state["ebay_token_cache"] = {"access_token": data["access_token"], "expires_at": time.time() + int(data.get("expires_in", 7200)) - 60}
    return data["access_token"]

def search_ebay_listings(query: str, limit: int = 3) -> str:
    """Search live eBay product listings by keyword."""
    st.session_state.ebay_searches_count += 1
    try:
        token = get_ebay_access_token()
        host, _ = _ebay_hosts()
        resp = requests.get(
            f"{host}/buy/browse/v1/item_summary/search",
            headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
            params={"q": query, "limit": min(max(limit, 1), 10)},
            timeout=12,
        )
        if not resp.ok:
            return f"EBAY_API_ERROR ({resp.status_code}): {resp.text}"
        items = resp.json().get("itemSummaries", [])
        if not items:
            return f"No eBay listings found for '{query}'."
        results = []
        for item in items:
            p = item.get("price", {})
            title = item.get("title", "Item")
            img = item.get("image", {}).get("imageUrl", "")
            link = item.get("itemWebUrl", "")
            line = f"- **{title}** — **{p.get('value')} {p.get('currency')}**"
            if link:
                line += f" | [View on eBay]({link})"
            if img:
                line += f"\n  ![]({img})"
            results.append(line)
        return "\n\n".join(results)
    except Exception as e:
        return f"EBAY_API_ERROR: {str(e)}"

def generate_with_fallback(history):
    last_err = None
    sys_prompt = (
        f"You are Nexora AI, representing '{st.session_state.company_name}'. Profile: {st.session_state.company_context} "
        "Respond immediately, concisely, and naturally in the user's language (Somali or English). "
        "ALWAYS call `search_ebay_listings` whenever asked about any product, model, or price. "
        "Show exact titles, prices, images, and links returned by the tool without inventing URLs."
    )
    for model_name in GEMINI_MODELS:
        try:
            res = st.session_state.gemini.models.generate_content(
                model=model_name,
                contents=history,
                config=types.GenerateContentConfig(system_instruction=sys_prompt, tools=[search_ebay_listings]),
            )
            return res.text or "No response generated."
        except APIError as err:
            last_err = err
            if err.code in (404, 429, 500, 503, 504):
                continue
            return f"⚠️ **API Error ({err.code}):** {err.message}"
        except Exception as e:
            return f"⚠️ **Error:** {str(e)}"
    return f"⚠️ **Model Error ({last_err.code if last_err else 'Timeout'}):** {last_err.message if last_err else 'Please try again.'}"

with st.sidebar:
    st.markdown("### ✨ Nexora AI\n`ENTERPRISE SAAS PLATFORM`")
    page = st.radio("Navigation", ["💬 AI Support & Commerce", "📊 Enterprise Analytics", "🏢 Company Settings"], label_visibility="collapsed")
    st.markdown("---")
    quick_prompt = None
    if page == "💬 AI Support & Commerce":
        st.markdown("#### ⚡ Quick Corporate Demos")
        if st.button("📱 Qiimaha iPhone 16 Pro Max", use_container_width=True):
            quick_prompt = "Raadi qiimaha iPhone 16 Pro Max ee eBay"
                                 
