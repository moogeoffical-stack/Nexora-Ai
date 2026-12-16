import base64
import datetime as dt
import os
import re
import time
from typing import Any

import requests
import streamlit as st
from google import genai
from google.genai import types

try:
    from supabase import create_client
except ImportError:
    create_client = None


# ============================================================
# NEXORA AI — Enterprise Support & eBay Commerce
# ============================================================

st.set_page_config(
    page_title="Nexora AI | Enterprise",
    page_icon="✨",
    layout="wide",
)

st.markdown(
    """
    <style>
    #MainMenu, footer {visibility: hidden;}
    header {background: transparent !important;}
    .stApp {
        background: radial-gradient(circle at top right, #1e1b4b 0%,
        #090d16 55%, #04060b 100%);
        color: #f8fafc;
    }
    .block-container {padding-top: 1.3rem; max-width: 1100px;}
    [data-testid="stSidebar"] {
        background: rgba(15, 23, 42, .96);
        border-right: 1px solid rgba(99, 102, 241, .28);
    }
    [data-testid="stChatMessage"] {
        background: rgba(15, 23, 42, .82);
        border: 1px solid rgba(129, 140, 248, .25);
        border-radius: 16px;
        padding: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_secret(name: str, default: str = "") -> str:
    """Read a secret from Streamlit Secrets first, then environment."""
    value = None
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None

    if value is None or str(value).strip() == "":
        value = os.getenv(name, default)

    return str(value).replace("\n", "").replace("\r", "").strip() if value is not None else default


# ---- Configuration ----
GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash")

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = get_secret("EBAY_ENV", "production").lower()
EBAY_MARKETPLACE = get_secret("EBAY_MARKETPLACE_ID", "EBAY_US")

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_ANON_KEY")

if EBAY_ENV not in ("production", "sandbox"):
    EBAY_ENV = "production"

if not GEMINI_API_KEY:
    st.error("Missing GEMINI_API_KEY. Add it to Render Environment Variables.")
    st.stop()

# ---- Session state ----
defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": (
        "Customer support and product discovery assistant. "
        "Follow the company's approved policies. Never claim an order was "
        "checked unless a real order system is connected."
    ),
    "messages": [],
    "ebay_searches_count": 0,
    "local_logs": [],
    "ebay_token_cache": None,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if not st.session_state.messages:
    st.session_state.messages = [{
        "role": "assistant",
        "content": (
            f"Welcome to **{st.session_state.company_name}** powered by "
            "**Nexora AI** ✨\n\n"
            "Ask a business question or search products from eBay."
        ),
        "products": [],
    }]

# ---- Gemini client ----
try:
    if "gemini_client" not in st.session_state:
        st.session_state.gemini_client = genai.Client(api_key=GEMINI_API_KEY)
except Exception as exc:
    st.error(f"Could not initialize Gemini: {exc}")
    st.stop()


# ---- Supabase ----
supabase_client = None
supabase_init_error = None
if SUPABASE_URL and SUPABASE_KEY and create_client:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as exc:
        supabase_init_error = str(exc)
elif SUPABASE_URL and SUPABASE_KEY and not create_client:
    supabase_init_error = "Install supabase package in requirements.txt."
elif not SUPABASE_URL or not SUPABASE_KEY:
    supabase_init_error = "SUPABASE_URL or SUPABASE_ANON_KEY is missing."


def save_interaction(question: str, answer: str) -> None:
    row = {
        "company_name": st.session_state.company_name,
        "user_query": question,
        "ai_response": answer,
    }
    st.session_state.local_logs.insert(
        0,
        {
            "Time": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "Company": st.session_state.company_name,
            "Query": question[:120],
            "Status": "Saved locally",
        },
    )
    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert(row).execute()
            st.session_state.local_logs[0]["Status"] = "Saved to Supabase"
        except Exception as exc:
            st.session_state.local_logs[0]["Status"] = "Supabase save failed"
            st.session_state["last_supabase_error"] = str(exc)


# ---- eBay API ----
def ebay_hosts():
    if EBAY_ENV == "sandbox":
        return "https://api.sandbox.ebay.com"
    return "https://api.ebay.com"


def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET.")

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

    host = ebay_hosts()
    credentials = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode("utf-8")
    ).decode("ascii")

    response = requests.post(
        f"{host}/identity/v1/oauth2/token",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {credentials}",
        },
        data={
            "grant_type": "client_credentials",
            # eBay's OAuth scope is the production API scope for both environments.
            "scope": "https://api.ebay.com/oauth/api_scope",
        },
        timeout=20,
    )
    if not response.ok:
        raise RuntimeError(
            f"eBay token request failed ({response.status_code}): "
            f"{response.text[:500]}"
        )

    token_data = response.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("eBay did not return an access token.")

    expires_in = int(token_data.get("expires_in", 7200))
    st.session_state.ebay_token_cache = {
        "access_token": access_token,
        "expires_at": time.time() + max(expires_in - 90, 60),
    }
    return access_token


def extract_image(item: dict) -> str:
    """Handle the common Browse API image fields."""
    image = item.get("image") or {}
    if image.get("imageUrl"):
        return image["imageUrl"]

    thumbnails = item.get("thumbnailImages") or []
    for thumb in thumbnails:
        if thumb.get("imageUrl"):
            return thumb["imageUrl"]

    # Some item responses expose additional image objects.
    images = item.get("additionalImages") or []
    for extra in images:
        if extra.get("imageUrl"):
            return extra["imageUrl"]

    return ""


def search_ebay_listings(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Return normalized live listing data; never fabricate listing details."""
    if not query.strip():
        return []

    st.session_state.ebay_searches_count += 1
    token = get_ebay_access_token()
    response = requests.get(
        f"{ebay_hosts()}/buy/browse/v1/item_summary/search",
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACE,
            "Accept": "application/json",
        },
        params={
            "q": query.strip(),
            "limit": min(max(int(limit), 1), 10),
        },
        timeout=25,
    )

    if not response.ok:
        raise RuntimeError(
            f"eBay search failed ({response.status_code}): "
            f"{response.text[:500]}"
        )

    data = response.json()
    items = data.get("itemSummaries") or []
    normalized = []

    for item in items:
        price = item.get("price") or {}
        title = item.get("title") or "Untitled listing"
        url = item.get("itemWebUrl") or ""
        value = price.get("value")
        currency = price.get("currency") or ""
        condition = item.get("condition") or item.get("conditionId") or "Not specified"
        image_url = extract_image(item)

        normalized.append({
            "title": title,
            "price": value,
            "currency": currency,
            "condition": str(condition),
            "url": url,
            "image": image_url,
            "seller": (item.get("seller") or {}).get("username", ""),
        })

    return normalized


def looks_like_product_search(text: str) -> bool:
    """Conservative intent detection for product/price/marketplace queries."""
    lower = text.lower()
    terms = (
        "ebay", "price", "prices", "cost", "buy", "purchase", "listing",
        "product", "products", "search", "find", "iphone", "ipad",
        "macbook", "laptop", "phone", "samsung", "playstation",
        "xbox", "camera", "headphones", "show me",
    )
    return any(term in lower for term in terms)


def make_product_context(products: list[dict]) -> str:
    if not products:
        return "The eBay search returned no listings."
    lines = []
    for index, item in enumerate(products, 1):
        lines.append(
            f"{index}. {item['title']} | Price: {item['price']} "
            f"{item['currency']} | Condition: {item['condition']} | "
            f"URL: {item['url'] or 'No URL returned'} | "
            f"Image URL: {item['image'] or 'No image URL returned'}"
        )
    return "\n".join(lines)


# ---- Gemini response ----
def ask_gemini(question: str, product_context: str = "") -> str:
    system_instruction = (
        f"You are Nexora AI, representing {st.session_state.company_name}. "
        f"Company information and policies: {st.session_state.company_context}\n"
