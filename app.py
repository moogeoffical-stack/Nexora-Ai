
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
# NEXORA AI — ENTERPRISE SUPPORT & COMMERCE
# ==========================================

st.set_page_config(
    page_title="Nexora AI | Enterprise",
    page_icon="✨",
    layout="wide"
)


# ==========================================
# 1. SECRETS
# ==========================================

def get_secret(name, default=""):
    try:
        value = st.secrets.get(name, default)
        return str(value).strip() if value else default
    except Exception:
        return os.getenv(name, default).strip()


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")

GEMINI_MODEL = get_secret(
    "GEMINI_MODEL",
    "gemini-3.8-flash"
)

SUPABASE_URL = get_secret("SUPABASE_URL")

SUPABASE_ANON_KEY = get_secret(
    "SUPABASE_ANON_KEY"
)

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")

EBAY_CLIENT_SECRET = get_secret(
    "EBAY_CLIENT_SECRET"
)

EBAY_ENV = get_secret(
    "EBAY_ENV",
    "SANDBOX"
).upper()

EBAY_MARKETPLACE_ID = get_secret(
    "EBAY_MARKETPLACE_ID",
    "EBAY_US"
)


# ==========================================
# 2. GEMINI CONNECTION
# ==========================================

@st.cache_resource
def connect_gemini(api_key):

    if not api_key:
        return None

    return genai.Client(
        api_key=api_key
    )


gemini_client = connect_gemini(
    GEMINI_API_KEY
)


# ==========================================
# 3. SUPABASE CONNECTION
# ==========================================

@st.cache_resource
def connect_supabase(url, key):

    if not url or not key:
        return None

    if create_client is None:
        return None

    try:
        return create_client(url, key)

    except Exception:
        return None


supabase_client = connect_supabase(
    SUPABASE_URL,
    SUPABASE_ANON_KEY
)


# ==========================================
# 4. SESSION DATA
# ==========================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "company_name" not in st.session_state:
    st.session_state.company_name = (
        "Nexora Enterprise"
    )

if "company_context" not in st.session_state:
    st.session_state.company_context = (
        "Nexora AI provides professional "
        "customer support and product discovery."
    )

if "local_logs" not in st.session_state:
    st.session_state.local_logs = []

if "quick_prompt" not in st.session_state:
    st.session_state.quick_prompt = ""


# ==========================================
# 5. SAVE CUSTOMER INTERACTIONS
# ==========================================

def save_interaction(question, answer):

    record = {
        "company_name": st.session_state.company_name,
        "user_query": question,
        "ai_response": answer
    }

    st.session_state.local_logs.append({
        "time": dt.datetime.now(
            dt.timezone.utc
        ).isoformat(),
        **record
    })

    if supabase_client:

        try:
            supabase_client.table(
                "nexora_logs"
            ).insert(record).execute()

        except Exception as error:
            st.session_state["db_error"] = str(error)
        
# ==========================================
# 6. EBAY MARKETPLACE CONNECTION
# ==========================================

def ebay_api_base():

    if EBAY_ENV == "PRODUCTION":
        return "https://api.ebay.com"

    return "https://api.sandbox.ebay.com"


@st.cache_data(ttl=300, show_spinner=False)
def get_ebay_access_token():

    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        return None

    credentials = (
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}"
    )

    encoded_credentials = base64.b64encode(
        credentials.encode("utf-8")
    ).decode("utf-8")

    url = f"{ebay_api_base()}/identity/v1/oauth2/token"

    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/x-www-form-urlencoded"
    }

    data = {
        "grant_type": "client_credentials",
        "scope": "https://api.ebay.com/oauth/api_scope"
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            data=data,
            timeout=20
        )

        response.raise_for_status()

        return response.json().get("access_token")

    except requests.RequestException:
        return None


# ==========================================
# 7. SEARCH EBAY PRODUCTS
# ==========================================

def search_ebay_listings(query, limit=6):

    token = get_ebay_access_token()

    if not token:
        return []

    url = (
        f"{ebay_api_base()}"
        "/buy/browse/v1/item_summary/search"
    )

    headers = {
        "Authorization": f"Bearer {token}",
        "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACE_ID
    }

    params = {
        "q": query,
        "limit": limit
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=20
        )

        response.raise_for_status()

        return response.json().get(
            "itemSummaries", []
        )

    except requests.RequestException:
        return []


# ==========================================
# 8. CLEAN PRODUCT SEARCH QUERY
# ==========================================

def clean_search_query(question):

    query = re.sub(
        r"(?i)\b(show me|find|search for|"
        r"buy|price of|how much is|"
        r"raadi|ii raadi|imisa|qiimaha)\b",
        "",
        question
    )

    return query.strip(" ?!.,") or question.strip()


# ==========================================
# 9. DETECT PRODUCT QUESTIONS
# ==========================================

def looks_like_product_search(question):

    keywords = [
        "iphone",
        "samsung",
        "laptop",
        "computer",
        "phone",
        "mobile",
        "camera",
        "headphones",
        "watch",
        "price",
        "buy",
        "product",
        "qiime",
        "qiimaha",
        "imisa",
        "telefoon",
        "alaab",
        "raadi",
        "iibso"
    ]

    text = question.lower()

    return any(
        word in text for word in keywords
    )


# ==========================================
# 10. PRODUCT INFORMATION FOR GEMINI
# ==========================================

def make_product_context(products):

    if not products:
        return ""

    lines = []

    for product in products:

        title = product.get(
            "title", "Unknown product"
        )

        price_info = product.get("price", {})

        price = price_info.get(
            "value", "Price unavailable"
        )

        currency = price_info.get(
            "currency", ""
        )

        link = product.get(
            "itemWebUrl", ""
        )

        lines.append(
            f"Product: {title}\n"
            f"Price: {price} {currency}\n"
            f"Link: {link}"
        )

    return "\n\n".join(lines)
    
