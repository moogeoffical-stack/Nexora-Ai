import base64
import os
import time
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Nexora AI | Enterprise Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed",
)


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


def _ebay_hosts():
    if EBAY_ENV == "sandbox":
        return "https://ebay.com", "https://ebay.com"
    return "https://ebay.com", "https://ebay.com"


def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError(
            "Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET in Streamlit Secrets."
        )

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

    _, api_host = _ebay_hosts()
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
            "scope": "https://ebay.com",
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
    """Search live eBay product listings by keyword and return titles, prices, conditions, and links."""
    try:
        token = get_ebay_access_token()
        _, api_host = _ebay_hosts()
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
            results.append(
                f"- {item.get('title')} | {price.get('value')} {price.get('currency')} | Condition: {item.get('condition', 'N/A')} | URL: {item.get('itemWebUrl')}"
            )
        return "\n".join(results)
    except Exception as e:
        return f"eBay search failed: {str(e)}"


st.title("🤖 Nexora AI | Enterprise Support")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask Nexora AI or search eBay products..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            history = [
                types.Content(
                    role="model" if m["role"] == "assistant" else "user",
                    parts=[types.Part.from_text(text=m["content"])],
                )
                for m in st.session_state.messages
            ]

            response = gemini.models.generate_content(
                model=GEMINI_MODEL,
                contents=history,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "You are Nexora AI, a helpful enterprise support and shopping assistant. "
                        "Use the search_ebay_listings tool whenever the user asks to find products, check prices, or search eBay."
                    ),
                    tools=[search_ebay_listings],
                ),
            )
            reply = response.text or "I couldn't generate a response."
            st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})
