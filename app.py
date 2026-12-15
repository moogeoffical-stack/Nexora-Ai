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
    margin-bottom: 1.5rem;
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
[data-testid="stChatMessage"] {
    background-color: rgba(30, 41, 59, 0.65);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 14px;
    padding: 1rem 1.2rem;
}
div.stButton > button {
    background: rgba(30, 41, 59, 0.85);
    color: #e2e8f0;
    border: 1px solid rgba(99, 102, 241, 0.4);
    border-radius: 10px;
    width: 100%;
}
div.stButton > button:hover {
    background: rgba(79, 70, 229, 0.35);
    border-color: #818cf8;
    color: #ffffff;
}
</style>
""", unsafe_allow_html=True)

def get_secret(name, default=None):
    try:
        val = st.secrets.get(name)
        if val:
            return val
    except Exception:
        pass
    return os.getenv(name, default)

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")
EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = (get_secret("EBAY_ENV", "production") or "production").strip().lower()

if not GEMINI_API_KEY:
    st.error("⚠️ Please add GEMINI_API_KEY in Streamlit Secrets.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(api_key=GEMINI_API_KEY)

WELCOME_MSG = "Welcome to **Nexora AI**! ✨ How can I assist you today? I can also search live **eBay** listings."

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]

def _ebay_hosts():
    if EBAY_ENV == "sandbox":
        return "https://ebay.com", "https://ebay.com"
    return "https://ebay.com", "https://ebay.com"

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
    resp.raise_for_status()
    data = resp.json()
    st.session_state["ebay_token_cache"] = {
        "access_token": data["access_token"],
        "expires_at": time.time() + int(data.get("expires_in", 7200)) - 60,
    }
    return data["access_token"]

def search_ebay_listings(query: str, limit: int = 5) -> str:
    """Search live eBay product listings by keyword."""
    try:
        token = get_ebay_access_token()
        api_host, _ = _ebay_hosts()
        resp = requests.get(
            f"{api_host}/buy/browse/v1/item_summary/search",
            headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
            params={"q": query, "limit": min(max(limit, 1), 10)},
            timeout=15,
        )
        resp.raise_for_status()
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
        return f"eBay search error: {str(e)}"

with st.sidebar:
    st.markdown("### ⚙️ Nexora AI")
    if st.button("🗑️ Clear Chat"):
        st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]
        st.rerun()

st.markdown("""
<div class="nexora-header">
    <div>
        <div class="nexora-title">✨ Nexora AI | Enterprise Support</div>
        <div class="nexora-subtitle">Intelligent Assistant & Live eBay Marketplace Search</div>
    </div>
    <div class="status-badge">● System Online</div>
</div>
""", unsafe_allow_html=True)

def run_chat(text: str):
    st.session_state.messages.append({"role": "user", "content": text})
    history = [
        types.Content(
            role="model" if m["role"] == "assistant" else "user",
            parts=[types.Part.from_text(text=m["content"])],
        )
        for m in st.session_state.messages
        if m["content"] != WELCOME_MSG
    ]
    try:
        res = st.session_state.gemini.models.generate_content(
            model=GEMINI_MODEL,
            contents=history,
            config=types.GenerateContentConfig(
                system_instruction="You are Nexora AI. Reply in the user's language (Somali or English). Use search_ebay_listings when asked about products or eBay prices, keeping product images and links.",
                tools=[search_ebay_listings],
            ),
        )
        reply = res.text or "No response generated."
    except APIError as err:
        reply = f"⚠️ **API Error ({err.code}):** {err.message}"
    except Exception as e:
        reply = f"⚠️ **Error:** {str(e)}"
    st.session_state.messages.append({"role": "assistant", "content": reply})

for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
        st.markdown(msg["content"])

if len(st.session_state.messages) == 1:
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("📱 iPhone 15 Pro eBay"):
            run_chat("iPhone 15 Pro eBay imisa ayaa la siiyaa?")
            st.rerun()
    with c2:
        if st.button("💻 MacBook Air M2"):
            run_chat("Search eBay for MacBook Air M2")
            st.rerun()
    with c3:
        if st.button("🎧 Sony XM5"):
            run_chat("Find Sony WH-1000XM5 on eBay")
            st.rerun()

if prompt := st.chat_input("Ask Nexora AI or search eBay products..."):
    run_chat(prompt)
    st.rerun()
    
