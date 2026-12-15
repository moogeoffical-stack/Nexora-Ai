import base64
import os
import time
import requests
import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import APIError

# 1. Page Configuration
st.set_page_config(
    page_title="Nexora AI | Enterprise Support & Shopping",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 2. Premium Enterprise UI Styling (Custom CSS)
st.markdown(
    """
    <style>
    @import url('https://googleapis.com');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    /* Hide default Streamlit footer */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {background: transparent !important;}

    /* Main container spacing */
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 6rem !important;
        max-width: 880px !important;
    }

    /* Custom Gradient Header Banner */
    .nexora-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #312e81 100%);
        border: 1px solid rgba(99, 102, 241, 0.35);
        border-radius: 18px;
        padding: 1.4rem 1.75rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.35);
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
    }
    .nexora-title {
        font-size: 1.6rem;
        font-weight: 700;
        color: #ffffff;
        margin: 0;
        line-height: 1.25;
    }
    .nexora-subtitle {
        color: #cbd5e1;
        font-size: 0.88rem;
        margin-top: 0.35rem;
    }
    .status-badge {
        background: rgba(16, 185, 129, 0.15);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.45);
        padding: 0.4rem 0.85rem;
        border-radius: 9999px;
        font-size: 0.78rem;
        font-weight: 600;
        white-space: nowrap;
    }

    /* Chat Message Bubbles */
    [data-testid="stChatMessage"] {
        background-color: rgba(30, 41, 59, 0.65);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 14px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.75rem;
    }

    /* Quick Prompt Buttons */
    div.stButton > button {
        background: rgba(30, 41, 59, 0.85);
        color: #e2e8f0;
        border: 1px solid rgba(99, 102, 241, 0.4);
        border-radius: 10px;
        padding: 0.55rem 0.9rem;
        font-size: 0.85rem;
        transition: all 0.2s ease;
        width: 100%;
    }
    div.stButton > button:hover {
        background: rgba(79, 70, 229, 0.35);
        border-color: #818cf8;
        color: #ffffff;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# 3. Secrets & Configuration
def get_secret(name, default=None):
    try:
        value = st.secrets.get(name)
        if value:
            return value
    except Exception:
        pass
    return os.getenv(name, default)


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = (get_secret("EBAY_ENV", "production") or "production").strip().lower()

if not GEMINI_API_KEY:
    st.error("⚠️ Please add GEMINI_API_KEY in your Streamlit Secrets settings.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(api_key=GEMINI_API_KEY)

WELCOME_MSG = (
    "Welcome to **Nexora AI**! ✨ How can I assist you today?\n\n"
    "I can answer enterprise support questions or search **live eBay listings** with real-time prices, images, and links."
)

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]

gemini = st.session_state.gemini


# 4. eBay API Functions
def _ebay_hosts():
    if EBAY_ENV == "sandbox":
        return "https://ebay.com", "https://ebay.com"
    return "https://ebay.com", "https://ebay.com"


def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET in Streamlit Secrets.")

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

    api_host, scope = _ebay_hosts()
    token_url = f"{api_host}/identity/v1/oauth2/token"
    basic_auth = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode("utf-8")
    ).decode("utf-8")

    resp = requests.post(
        token_url,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {basic_auth}",
        },
        data={
            "grant_type": "client_credentials",
            "scope": scope,
        },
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
    """Search live eBay product listings by keyword and return titles, prices, conditions, images, and links."""
    try:
        token = get_ebay_access_token()
        api_host, _ = _ebay_hosts()
        search_url = f"{api_host}/buy/browse/v1/item_summary/search"

        resp = requests.get(
            search_url,
            headers={
                "Authorization": f"Bearer {token}",
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
            },
            params={"q": query, "limit": min(max(limit, 1), 10)},
            timeout=15,
        )
        resp.raise_for_status()
        items = resp.json().get("itemSummaries", [])

        if not items:
            return f"No eBay listings found for '{query}'."

        results = []
        for item in items:
            price = item.get("price", {})
            title = item.get("title", "Unknown Item")
            val = price.get("value", "N/A")
            curr = price.get("currency", "USD")
            cond = item.get("condition", "N/A")
            url = item.get("itemWebUrl", "#")
            img_url = item.get("image", {}).get("imageUrl", "")
            img_md = f"\n  ![{title}]({img_url})" if img_url else ""
            results.append(
                f"- **{title}** — **{val} {curr}** ({cond}) | [View on eBay]({url}){img_md}"
            )
        return "\n\n".join(results)
    except Exception as e:
        return f"eBay search error: {str(e)}"


# 5. Sidebar Controls
with st.sidebar:
    st.markdown("### ⚙️ Nexora AI Control Panel")
    st.caption(f"Model: `{GEMINI_MODEL}`")
    st.caption(f"eBay Mode: `{EBAY_ENV.upper()}`")
    st.divider()
    if st.button("🗑️ Clear Conversation", use_container_width=True):
        st.session_state.messages = [{"role": "assistant", "content": WELCOME_MSG}]
        st.rerun()
    st.divider()
    st.markdown(
        "**Tips:**\n"
        "- Ask in Somali or English.\n"
        "- Ask for live prices on eBay (e.g., *iPhone 15 Pro Max price on eBay*)."
    )


# 6. Top Enterprise Header
st.markdown(
    """
    <div class="nexora-header">
        <div>
            <div class="nexora-title">✨ Nexora AI | Enterprise Support</div>
            <div class="nexora-subtitle">Intelligent Assistant & Live eBay Marketplace Search</div>
        </div>
        <div class="status-badge">● System Online</div>
    </div>
    """,
    unsafe_allow_html=True,
)


# 7. Helper to Process Chat Input
def process_user_message(user_text: str):
    st.session_state.messages.append({"role": "user", "content": user_text})
    with st.chat_message("user", avatar="👤"):
        st.markdown(user_text)

    with st.chat_message("assistant", avatar="✨"):
        with st.spinner("Nexora AI is thinking..."):
            history = []
            for m in st.session_state.messages:
                if m["content"] == WELCOME_MSG:
                    continue
                role = "model" if m["role"] == "assistant" else "user"
                history.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=m["content"])],
                    )
                )

            try:
                response = gemini.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=history,
                    config=types.GenerateContentConfig(
                        system_instruction=(
                            "You are Nexora AI, a polite, smart enterprise support and shopping assistant. "
                            "Respond in the same language the user writes in (such as Somali or English). "
                            "Use the search_ebay_listings tool whenever the user asks to find products, check prices, or search eBay. "
                            "Preserve the product image markdown links, bold titles, prices, and eBay links returned by the tool."
                        ),
                        tools=[search_ebay_listings],
                        temperature=0.4,
                    ),
                )
                reply = response.text or "I couldn't generate a response. Please try again."
            except APIError as api_err:
                reply = f"⚠️ **Gemini API Error ({api_err.code}):** {api_err.message}"
            except Exception as e:
                reply = f"⚠️ **Unexpected Error:** {str(e)}"

            st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})


# 8. Render Chat History
for msg in st.session_state.messages:
    avatar = "✨" if msg["role"] == "assistant" else "👤"
    with st.chat_message(msg["role"], avatar=avatar):
