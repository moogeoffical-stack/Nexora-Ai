import base64
import json
import os
import time
import requests
import streamlit as st
from google import genai
from google.genai import types

# =========================================================
# 1. PAGE SETTINGS
# =========================================================

st.set_page_config(
    page_title="Nexora AI | Enterprise Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# =========================================================
# 2. SECRET MANAGEMENT
# =========================================================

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
    st.error("Please add GEMINI_API_KEY in your Streamlit Secrets settings.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(api_key=GEMINI_API_KEY)

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Welcome to **Nexora AI**! How can I assist you today? I can also search live **eBay** listings for you.",
        }
    ]

gemini = st.session_state.gemini

# =========================================================
# 3. EBAY BROWSE API INTEGRATION
# =========================================================

def _ebay_hosts():
    if EBAY_ENV == "sandbox":
        return "https://ebay.com", "https://ebay.com"
    return "https://api.ebay.com", "https://api.ebay.com"


def get_ebay_access_token() -> str:
    """Fetch and cache an eBay OAuth application access token."""
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError(
            "Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET in Streamlit Secrets / environment."
        )

    cached = st.session_state.get("ebay_token_cache")
    if cached and time.time() < cached.get("expires_at", 0):
        return cached["access_token"]

    _, api_host = _ebay_hosts()
    token_url = f"{api_host}/identity/v1/oauth2/token"
    basic_auth = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode("utf-8")
    ).decode("utf-8")

    resp = requests.post(
        token_url,
        headers={
            "Authorization": f"Basic {basic_auth}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope",
        },
        timeout=15,
    )
    resp.raise_for_status()
    payload = resp.json()
    access_token = payload["access_token"]
    expires_in = int(payload.get("expires_in", 7200))

    st.session_state.ebay_token_cache = {
        "access_token": access_token,
        "expires_at": time.time() + max(60, expires_in - 120),
    }
    return access_token


def search_ebay_products(query: str, max_results: int = 5) -> str:
    """Search active eBay listings by keyword and return formatted JSON results."""
    try:
        token = get_ebay_access_token()
        _, api_host = _ebay_hosts()
        limit = max(1, min(int(max_results or 5), 10))

        resp = requests.get(
            f"{api_host}/buy/browse/v1/item_summary/search",
            headers={
                "Authorization": f"Bearer {token}",
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
                "Content-Type": "application/json",
            },
            params={
                "q": query,
                "limit": limit,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        items = []
        for summary in data.get("itemSummaries", [])[:limit]:
            price_obj = summary.get("price") or {}
            shipping_list = summary.get("shippingOptions") or []
            shipping_cost = None
            if shipping_list:
                sc = (shipping_list[0].get("shippingCost") or {})
                if sc.get("value") is not None:
                    shipping_cost = f"{sc.get('value')} {sc.get('currency', '')}".strip()

            items.append(
                {
                    "title": summary.get("title"),
                    "price": f"{price_obj.get('value', 'N/A')} {price_obj.get('currency', '')}".strip(),
                    "shipping": shipping_cost or "See listing",
                    "condition": summary.get("condition", "N/A"),
                    "item_web_url": summary.get("itemWebUrl"),
                }
            )

        return json.dumps(
            {
                "query": query,
                "total": data.get("total", len(items)),
                "items": items,
            },
            ensure_ascii=False,
        )
    except Exception as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)


# =========================================================
# 4. ULTRA-MODERN DESIGN (NEXORA AI GLASSMORPHISM UI)
# =========================================================

st.markdown(
    """
    <style>
    @import url('https://googleapis.com');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }

    .stApp {
        background: radial-gradient(circle at 10% 10%, #0f294a 0%, #060d1a 45%, #02040a 100%);
        color: #f8fafc;
    }

    header[data-testid="stHeader"] {
        background: transparent;
    }

    .nexora-hero {
        background: linear-gradient(135deg, rgba(15, 38, 68, 0.85) 0%, rgba(12, 74, 110, 0.75) 50%, rgba(30, 58, 138, 0.85) 100%);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        padding: 36px 32px;
        border-radius: 24px;
        border: 1px solid rgba(56, 189, 248, 0.35);
        box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.15);
        margin-bottom: 28px;
    }

    .nex-top-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        align-items: center;
        margin-bottom: 16px;
    }

    .nex-badge {
        display: inline-flex;
        align-items: center;
        background: rgba(56, 189, 248, 0.15);
        color: #7dd3fc;
        border: 1px solid rgba(56, 189, 248, 0.4);
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
        text-transform: uppercase;
    }

    .nex-badge-live {
        background: rgba(16, 185, 129, 0.15);
        color: #6ee7b7;
        border: 1px solid rgba(16, 185, 129, 0.4);
        box-shadow: 0 0 12px rgba(16, 185, 129, 0.2);
    }

    .nexora-title {
        font-size: 40px;
        font-weight: 800;
        background: linear-gradient(to right, #ffffff, #bae6fd);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: -1px;
        margin-bottom: 10px;
    }

    .nexora-subtitle {
        color: #cbd5e1;
        font-size: 16px;
        line-height: 1.6;
        margin-bottom: 26px;
        max-width: 800px;
    }

    .nex-stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 14px;
    }

    .nex-stat-card {
        background: rgba(6, 14, 28, 0.65);
        border: 1px solid rgba(125, 211, 252, 0.2);
        border-radius: 16px;
        padding: 16px 18px;
        transition: all 0.25s ease;
    }

    .nex-stat-card:hover {
        transform: translateY(-3px);
        border-color: rgba(56, 189, 248, 0.6);
        background: rgba(12, 26, 50, 0.85);
        box-shadow: 0 10px 25px -5px rgba(56, 189, 248, 0.15);
    }

    .nex-stat-value {
        font-size: 18px;
        font-weight: 800;
        color: #38bdf8;
    }

    .nex-stat-label {
        font-size: 13px;
        color: #94a3b8;
        margin-top: 4px;
    }

    [data-testid="stChatMessage"] {
        background: rgba(15, 23, 42, 0.6);
        border: 1px solid rgba(148, 163, 184, 0.15);
        border-radius: 16px;
        padding: 14px 18px;
        margin-bottom: 12px;
        backdrop-filter: blur(8px);
    }

    div.stButton > button {
        background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%);
        color: #ffffff;
        border: 1px solid rgba(125, 211, 252, 0.35);
        border-radius: 12px;
        font-weight: 600;
        padding: 0.55rem 1rem;
        transition: all 0.2s ease;
        box-shadow: 0 4px 14px 0 rgba(2, 132, 199, 0.35);
    }

    div.stButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 20px rgba(56, 189, 248, 0.5);
        border-color: #7dd3fc;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =========================================================
# 5. HERO BANNER & NEXORA AI SHOWCASE
# =========================================================

st.markdown(
    """
    <div class="nexora-hero">
        <div class="nex-top-bar">
            <span class="nex-badge">✨ ENTERPRISE AI</span>
            <span class="nex-badge nex-badge-live">● SYSTEM ONLINE</span>
        </div>
        <div class="nexora-title">🤖 Nexora AI</div>
        <div class="nexora-subtitle">
            Universal Multilingual Enterprise Customer Support — Intelligent AI assistant fluent in English, Somali, Arabic, and 100+ global languages, connected to eBay search.
        </div>
        <div class="nex-stats-grid">
            <div class="nex-stat-card">
                <div class="nex-stat-value">⚡ Neural Engine</div>
                <div class="nex-stat-label">Enterprise Intelligence</div>
            </div>
            <div class="nex-stat-card">
                <div class="nex-stat-value">🌍 100+ Languages</div>
                <div class="nex-stat-label">Global & Regional Fluency</div>
            </div>
            <div class="nex-stat-card">
                <div class="nex-stat-value">🛒 eBay Connected</div>
                <div class="nex-stat-label">Live Product Lookup</div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# =========================================================
# 6. AI ENGINE & STREAMING CHAT INTERFACE
# =========================================================

SYSTEM_INSTRUCTION = """
You are Nexora AI, a professional multilingual enterprise customer support assistant.
- Understand and respond fluently in the customer's language (English, Somali, Arabic, and 100+ languages).
- When a user asks to find, price-check, or search products/items on eBay, call `search_ebay_products`.
- Present eBay results clearly with title, price, condition, shipping info, and clickable markdown links when available.
- If `search_ebay_products` returns an `error` field, explain it clearly and helpfully in the user's language.
- Keep responses well-structured, accurate, polite, and easy to read.
"""

col1, col2 = st.columns([4, 1])
with col1:
    st.subheader("💬 Nexora AI Live Assistant")
with col2:
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Chat cleared! How can I assist you today?",
            }
        ]
        st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Ask Nexora AI any question or search eBay products...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        contents = []
        for m in st.session_state.messages:
            role = "user" if m["role"] == "user" else "model"
            if contents and contents[-1].role == role:
                contents[-1].parts[0].text += "\n" + m["content"]
            else:
                if not contents and role == "model":
                    continue
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=m["content"])],
                    )
                )

        models_to_try = [GEMINI_MODEL, "gemini-2.5-flash", "gemini-2.5-flash-lite"]
        models_to_try = list(dict.fromkeys(models_to_try))
        success = False

        for current_model in models_to_try:
            try:
                config = types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.4,
                    max_output_tokens=2048,
                    tools=[search_ebay_products],
                )

                # First call (non-streaming) to check if Gemini wants to call a tool
                first_resp = gemini.models.generate_content(
                    model=current_model,
                    contents=contents,
                    config=config,
                )

                tool_calls = first_resp.function_calls or []
                if tool_calls:
                    turn_contents = list(contents)
                    if first_resp.candidates and first_resp.candidates[0].content:
                        turn_contents.append(first_resp.candidates[0].content)

                    fn_response_parts = []
                    for call in tool_calls:
                        if call.name == "search_ebay_products":
                            args = call.args or {}
                            tool_output = search_ebay_products(
                                query=args.get("query", ""),
                                max_results=args.get("max_results", 5),
                            )
                            fn_response_parts.append(
                                types.Part.from_function_response(
                                    name=call.name,
                                    response={"result": tool_output},
                                )
                            )

                    turn_contents.append(
                        types.Content(role="user", parts=fn_response_parts)
                    )

                    def tool_response_generator():
                        stream = gemini.models.generate_content_stream(
                            model=current_model,
                            contents=turn_contents,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                temperature=0.4,
                                max_output_tokens=2048,
                            ),
                        )
                        for chunk in stream:
                            if chunk.text:
                                yield chunk.text

                    reply = st.write_stream(tool_response_generator())
                else:
                    def direct_response_generator():
                        stream = gemini.models.generate_content_stream(
                            model=current_model,
                            contents=contents,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                temperature=0.4,
                                max_output_tokens=2048,
                            ),
                        )
                        for chunk in stream:
                            if chunk.text:
                                yield chunk.text

                    reply = st.write_stream(direct_response_generator())

                st.session_state.messages.append({"role": "assistant", "content": reply})
                success = True
                break

            except Exception as e:
                if "503" in str(e) or "UNAVAILABLE" in str(e):
                    time.sleep(1)
                    continue
                else:
                    st.error(f"An error occurred: {e}")
                    break

        if not success:
            st.warning("Nexora AI is currently experiencing high traffic. Please send your message again in a few seconds.")
