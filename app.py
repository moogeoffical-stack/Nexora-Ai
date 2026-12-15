import base64
import os
import time
import requests
import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import APIError

st.set_page_config(page_title="Nexora AI | Enterprise Support", page_icon="✨", layout="wide")

st.markdown("""
<style>
#MainMenu, footer {visibility: hidden;}
header {background: transparent !important;}
.block-container {padding-top: 1.5rem !important; max-width: 880px !important;}
.nexora-header {
    background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #312e81 100%);
    border: 1px solid rgba(99, 102, 241, 0.35);
    border-radius: 18px;
    padding: 1.4rem 1.75rem;
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.nexora-title {font-size: 1.6rem; font-weight: 700; color: #ffffff; margin: 0;}
.nexora-subtitle {color: #cbd5e1; font-size: 0.88rem; margin-top: 0.3rem;}
.status-badge {
    background: rgba(16, 185, 129, 0.15);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.45);
    padding: 0.35rem 0.8rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
}
.feature-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.85rem;
    margin: 1rem 0 1.25rem 0;
}
.feature-card {
    background: rgba(30, 41, 59, 0.55);
    border: 1px solid rgba(99, 102, 241, 0.25);
    border-radius: 14px;
    padding: 1rem 1.15rem;
}
.feature-title {color: #e2e8f0; font-weight: 600; font-size: 0.92rem; margin-bottom: 0.25rem;}
.feature-desc {color: #94a3b8; font-size: 0.8rem; line-height: 1.4;}
[data-testid="stChatMessage"] {
    background-color: rgba(30, 41, 59, 0.65);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 14px;
    padding: 1rem 1.2rem;
}
[data-testid="stChatMessage"] img {
    max-width: 180px !important;
    border-radius: 10px;
    margin-top: 6px;
}
div.stButton > button {
    background: rgba(239, 68, 68, 0.15);
    color: #fca5a5;
    border: 1px solid rgba(239, 68, 68, 0.4);
    border-radius: 10px;
    font-size: 0.82rem;
    padding: 0.35rem 0.85rem;
}
div.stButton > button:hover {
    background: rgba(239, 68, 68, 0.3);
    border-color: #f87171;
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

if not GEMINI_API_KEY:
    st.error("⚠️ Please add GEMINI_API_KEY in Streamlit Secrets.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(timeout=15000),
    )

WELCOME_MSG = "Welcome to **Nexora AI**! ✨ How can I assist you today? Ask me anything or search live **eBay** products below."

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]
def _ebay_hosts():
    domain = ".".join(["api", "ebay", "com"])
    sandbox_domain = ".".join(["api", "sandbox", "ebay", "com"])
    prod_host = "https://" + domain
    sandbox_host = "https://" + sandbox_domain
    scope = prod_host + "/oauth/api_scope"
    if EBAY_ENV == "sandbox":
        return sandbox_host, scope
    return prod_host, scope

def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET in Streamlit Secrets.")
    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]
    api_host, scope = _ebay_hosts()
    auth = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    resp = requests.post(
        f"{api_host}/identity/v1/oauth2/token",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {auth}"},
        data={"grant_type": "client_credentials", "scope": scope},
        timeout=10,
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
    """Search live eBay product listings by keyword when the user asks about products or prices."""
    try:
        token = get_ebay_access_token()
        api_host, _ = _ebay_hosts()
        resp = requests.get(
            f"{api_host}/buy/browse/v1/item_summary/search",
            headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
            params={"q": query, "limit": min(max(limit, 1), 10)},
            timeout=10,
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
            img_md = f"\n  ![{title}]({img})" if img else ""
            results.append(f"- **{title}** — **{p.get('value')} {p.get('currency')}** | [View on eBay]({item.get('itemWebUrl')}){img_md}")
        return "\n\n".join(results)
    except Exception as e:
        return f"EBAY_API_ERROR: {str(e)}"

def needs_ebay_tool(text: str) -> bool:
    keywords = ["ebay", "buy", "price", "shop", "product", "search", "iib", "qiimo", "qiimaha", "alaab", "raadi", "find", "$"]
    lower_text = text.lower()
    return any(k in lower_text for k in keywords)

def generate_with_fallback(history, latest_prompt):
    last_err = None
    active_tools = [search_ebay_listings] if needs_ebay_tool(latest_prompt) else None
    for model_name in GEMINI_MODELS:
        try:
            res = st.session_state.gemini.models.generate_content(
                model=model_name,
                contents=history,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "You are Nexora AI, a friendly and intelligent assistant. "
                        "Always reply naturally in the user's language (Somali or English). "
                        "For greetings (like 'Hello', 'Sidee tahay') or general questions, answer directly and warmly. "
                        "When displaying eBay results from `search_ebay_listings`, include the exact product titles, prices, images, and links."
                    ),
                    tools=active_tools,
                ),
            )
            return res.text or "No response generated."
        except APIError as err:
            last_err = err
            if err.code in (404, 429, 500, 503):
                continue
            return f"⚠️ **API Error ({err.code}):** {err.message}"
        except Exception as e:
            return f"⚠️ **Error:** {str(e)}"
    return f"⚠️ **Model Error ({last_err.code if last_err else 'Timeout'}):** {last_err.message if last_err else 'Please try again.'}"

st.markdown("""
<div class="nexora-header">
    <div>
        <div class="nexora-title">✨ Nexora AI | Enterprise Support</div>
        <div class="nexora-subtitle">Intelligent Assistant & Live eBay Marketplace Search</div>
    </div>
    <div class="status-badge">● System Online</div>
</div>
""", unsafe_allow_html=True)

if len(st.session_state.messages) > 1:
    _, clear_col = st.columns([5, 1.5])
    with clear_col:
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]
            st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
        st.markdown(msg["content"])

if len(st.session_state.messages) == 1:
    st.markdown("""
    <div class="feature-grid">
        <div class="feature-card">
            <div class="feature-title">🛍️ Live eBay Search</div>
            <div class="feature-desc">Compare real-time product prices, images, and direct links from eBay.</div>
        </div>
        <div class="feature-card">
            <div class="feature-title">⚡ Instant Support</div>
            <div class="feature-desc">24/7 enterprise-grade AI assistance for customer and business queries.</div>
        </div>
        <div class="feature-card">
            <div class="feature-title">🌍 Multilingual AI</div>
            <div class="feature-desc">Communicate naturally in Somali, English, or any preferred language.</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

if prompt := st.chat_input("Ask Nexora AI or search eBay products..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="👤"):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar="✨"):
        with st.spinner("✨ Nexora AI is thinking..."):
            history = []
            for m in st.session_state.messages:
                if m["content"] != WELCOME_MSG:
                    role_name = "model" if m["role"] == "assistant" else "user"
                    part = types.Part.from_text(text=m["content"])
                    history.append(types.Content(role=role_name, parts=[part]))
            reply = generate_with_fallback(history, prompt)
        st.markdown(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})
        
