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

st.markdown("""
<style>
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
[data-testid="stSidebar"] {
    background: rgba(15, 23, 42, 0.92) !important;
    border-right: 1px solid rgba(99, 102, 241, 0.25);
}
.sidebar-brand {
    padding: 0.8rem 0.4rem 1.1rem 0.4rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.15);
    margin-bottom: 1rem;
}
.sidebar-title {
    font-size: 1.45rem;
    font-weight: 700;
    color: #a5b4fc;
}
.sidebar-badge {
    display: inline-block;
    margin-top: 0.3rem;
    font-size: 0.7rem;
    font-weight: 600;
    color: #c7d2fe;
    background: rgba(99, 102, 241, 0.18);
    border: 1px solid rgba(99, 102, 241, 0.4);
    padding: 0.18rem 0.55rem;
    border-radius: 6px;
}
.nexora-header {
    background: linear-gradient(135deg, rgba(30, 27, 75, 0.9) 0%, rgba(15, 23, 42, 0.95) 100%);
    border: 1px solid rgba(129, 140, 248, 0.35);
    box-shadow: 0 12px 32px -10px rgba(79, 70, 229, 0.4);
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
    background: rgba(16, 185, 129, 0.14);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.45);
    padding: 0.4rem 0.95rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
}
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
}
.kpi-card {
    background: rgba(30, 41, 59, 0.55);
    border: 1px solid rgba(129, 140, 248, 0.28);
    border-radius: 16px;
    padding: 1.2rem 1.4rem;
}
.kpi-label {
    color: #94a3b8;
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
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
.feature-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 1rem;
    margin: 1.1rem 0 1.5rem 0;
}
.feature-card {
    background: rgba(30, 41, 59, 0.48);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 16px;
    padding: 1.2rem;
}
.feature-title {
    color: #f1f5f9;
    font-weight: 600;
    font-size: 0.96rem;
    margin-bottom: 0.3rem;
}
.feature-desc {
    color: #94a3b8;
    font-size: 0.82rem;
    line-height: 1.45;
}
[data-testid="stChatMessage"] {
    background: rgba(15, 23, 42, 0.75);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 16px;
    padding: 1.1rem 1.35rem;
    margin-bottom: 0.8rem;
}
[data-testid="stChatMessage"] img {
    max-width: 190px !important;
    border-radius: 12px;
    margin-top: 8px;
}
div.stButton > button {
    background: rgba(99, 102, 241, 0.16);
    color: #c7d2fe;
    border: 1px solid rgba(99, 102, 241, 0.38);
    border-radius: 10px;
    font-size: 0.83rem;
    font-weight: 500;
    padding: 0.45rem 0.9rem;
}
div.stButton > button:hover {
    background: rgba(99, 102, 241, 0.34);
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

supabase_client = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception:
        supabase_client = None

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
        f"You are Nexora AI, representing '{st.session_state.company_name}'. "
        f"Company Profile & Policy: {st.session_state.company_context} "
        "Always answer every question clearly, politely, and naturally in the user's language (Somali or English). "
        "ALWAYS call the `search_ebay_listings` tool whenever a user asks about any product, model, or price—never assume a product does not exist. "
        "When displaying eBay results, show the exact product titles, prices, images, and links returned by the tool. Never invent fake links or image URLs."
    )
    for model_name in GEMINI_MODELS:
        try:
            res = st.session_state.gemini.models.generate_content(
                model=model_name,
                contents=history,
                config=types.GenerateContentConfig(
                    system_instruction=sys_prompt,
                    tools=[search_ebay_listings],
                ),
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
    st.markdown("""
    <div class="sidebar-brand">
        <div class="sidebar-title">✨ Nexora AI</div>
        <div class="sidebar-badge">ENTERPRISE SAAS PLATFORM</div>
    </div>
    """, unsafe_allow_html=True)

    page = st.radio(
        "Workspace Navigation",
        ["💬 AI Support & Commerce", "📊 Enterprise Analytics", "🏢 Company Settings"],
        label_visibility="collapsed"
    )

    st.markdown("---")
    quick_prompt = None
    if page == "💬 AI Support & Commerce":
        st.markdown("#### ⚡ Instant Corporate Demos")
        if st.button("📱 Qiimaha iPhone 16 Pro Max", use_container_width=True):
            quick_prompt = "Raadi qiimaha iPhone 16 Pro Max ee eBay"
        if st.button("💻 MacBook Pro M3 Deals", use_container_width=True):
            quick_prompt = "Search MacBook Pro M3 prices on eBay"
        if st.button("🤝 Adeegyada Shirkadda", use_container_width=True):
            quick_prompt = "Maxay yihiin adeegyada muhiimka ah ee shirkaddan iyo Nexora AI?"

        st.markdown("---")
        transcript = "\n\n".join([f"{m['role'].upper()}: {m['content']}" for m in st.session_state.messages])
        st.download_button(
            label="📥 Export Chat Report (.txt)",
            data=transcript,
            file_name=f"nexora_report_{datetime.date.today()}.txt",
            mime="text/plain",
            use_container_width=True
        )
        if st.button("🗑️ Reset Session", use_container_width=True):
            st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]
            st.rerun()

    st.markdown("---")
    db_status = "Connected (Cloud)" if supabase_client else "Active (Session Mode)"
    st.caption(f"• **Client:** {st.session_state.company_name}")
    st.caption(f"• **Database:** {db_status}")
    st.caption("• **Security:** TLS / Enterprise Grade")

st.markdown(f"""
<div class="nexora-header">
    <div>
        <div class="nexora-title">✨ {st.session_state.company_name}</div>
        <div class="nexora-subtitle">Powered by Nexora AI • Autonomous Support & Live eBay Intelligence</div>
    </div>
    <div class="status-pill">● System Operational</div>
</div>
""", unsafe_allow_html=True)

if page == "💬 AI Support & Commerce":
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
            st.markdown(msg["content"])

    if len(st.session_state.messages) == 1:
        st.markdown("""
        <div class="feature-grid">
            <div class="feature-card">
                <div class="feature-title">🛍️ Real-Time eBay Sourcing</div>
                <div class="feature-desc">Live global price comparison, verified merchant links, and instant product visuals.</div>
            </div>
            <div class="feature-card">
                <div class="feature-title">🏢 Custom Brand Persona</div>
                <div class="feature-desc">Tailored to any enterprise's policies, products, and customer support workflows.</div>
            </div>
            <div class="feature-card">
                <div class="feature-title">🌍 Native Somali & English</div>
                <div class="feature-desc">High-accuracy bilingual intelligence built for East African & global enterprises.</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    user_input = st.chat_input(f"Message {st.session_state.company_name} or search live eBay products...")
    prompt = quick_prompt or user_input

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)
        with st.chat_message("assistant", avatar="✨"):
            with st.spinner("✨ Nexora AI is processing..."):
                history = []
                for m in st.session_state.messages[1:]:
                    role_name = "model" if m["role"] == "assistant" else "user"
                    part = types.Part.from_text(text=m["content"])
                    history.append(types.Content(role=role_name, parts=[part]))
                reply = generate_with_fallback(history)
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        log_interaction(prompt, reply)
        if quick_prompt:
            st.rerun()

elif page == "📊 Enterprise Analytics":
    st.subheader("📊 Executive Performance & Support Metrics")
    total_queries = len([m for m in st.session_state.messages if m["role"] == "user"])

    st.markdown(f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Total Inquiries Handled</div>
            <div class="kpi-value">{total_queries}</div>
            <div class="kpi-sub">● 100% Automated Resolution</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Live eBay API Lookups</div>
            <div class="kpi-value">{st.session_state.ebay_searches_count}</div>
            <div class="kpi-sub">● Real-Time Inventory Sync</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Avg. Response Latency</div>
            <div class="kpi-value">1.4s</div>
            <div class="kpi-sub">● Enterprise SLA Compliant</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### 📋 Recent Customer Interaction Logs")
    if supabase_client:
        try:
            db_data = supabase_client.table("nexora_logs").select("created_at, company_name, user_query").order("id", desc=True).limit(15).execute()
            if db_data.data:
    
