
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


# ==========================================================
# NEXORA AI — ENTERPRISE SUPPORT & COMMERCE PLATFORM
# ==========================================================

st.set_page_config(
    page_title="Nexora AI | Enterprise",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -------------------- DESIGN --------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

.stApp {
    background: radial-gradient(circle at top right,
    #25215c 0%, #0b1020 42%, #050810 100%);
    color: #f8fafc;
    font-family: 'Inter', sans-serif;
}

.block-container {
    max-width: 1200px;
    padding-top: 1.5rem;
    padding-bottom: 3rem;
}

[data-testid="stSidebar"] {
    background: #0d1425;
    border-right: 1px solid #27345a;
}

[data-testid="stChatMessage"] {
    background: rgba(20, 30, 55, .85);
    border: 1px solid rgba(129, 140, 248, .25);
    border-radius: 16px;
    padding: 16px;
}

.stButton > button {
    border-radius: 12px;
    border: 1px solid #4654a8;
    background: linear-gradient(135deg,#3730a3,#4f46e5);
    color: white;
    font-weight: 600;
    min-height: 42px;
}

.stButton > button:hover {
    border-color: #a5b4fc;
    color: white;
}

[data-testid="stMetric"] {
    background: rgba(30,41,70,.7);
    padding: 16px;
    border: 1px solid #303d67;
    border-radius: 14px;
}

h1, h2, h3 {
    color: #e0e7ff !important;
}

a {
    color: #a5b4fc !important;
}

hr {
    border-color: #293653;
}
</style>
""", unsafe_allow_html=True)


# -------------------- SECRETS --------------------

def get_secret(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None

    if value is None or not str(value).strip():
        value = os.getenv(name, default)

    return str(value).strip() if value is not None else default


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash")

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = get_secret("EBAY_ENV", "sandbox").lower()
EBAY_MARKETPLACE = get_secret("EBAY_MARKETPLACE_ID", "EBAY_US")

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_ANON_KEY")

if EBAY_ENV not in ("sandbox", "production"):
    EBAY_ENV = "sandbox"


# -------------------- SESSION STATE --------------------

defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": (
        "You are a professional customer support assistant. "
        "Follow the company's approved policies. "
        "Never invent order information, refunds or delivery updates."
    ),
    "messages": [],
    "local_logs": [],
    "ebay_searches_count": 0,
    "ebay_token_cache": None,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# -------------------- GEMINI CONNECTION --------------------

gemini_client = None
gemini_error = None

if GEMINI_API_KEY:
    try:
        if "gemini_client" not in st.session_state:
            st.session_state.gemini_client = genai.Client(
                api_key=GEMINI_API_KEY
            )
        gemini_client = st.session_state.gemini_client
    except Exception as exc:
        gemini_error = str(exc)
else:
    gemini_error = "GEMINI_API_KEY is missing."


# -------------------- SUPABASE CONNECTION --------------------

supabase_client = None
supabase_error = None

if SUPABASE_URL and SUPABASE_KEY and create_client:
    try:
        supabase_client = create_client(
            SUPABASE_URL,
            SUPABASE_KEY
        )
    except Exception as exc:
        supabase_error = str(exc)
elif not SUPABASE_URL or not SUPABASE_KEY:
    supabase_error = "Supabase credentials are missing."
elif not create_client:
    supabase_error = "Install supabase package."


# -------------------- DATABASE LOGGING --------------------

def save_interaction(question: str, answer: str):
    row = {
        "company_name": st.session_state.company_name,
        "user_query": question,
        "ai_response": answer,
    }

    log = {
        "Time": dt.datetime.now(
            dt.timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "Company": st.session_state.company_name,
        "Query": question[:100],
        "Status": "Session only",
    }

    st.session_state.local_logs.insert(0, log)

    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert(
                row
            ).execute()

            log["Status"] = "Saved to cloud"

        except Exception as exc:
            log["Status"] = "Cloud save failed"
            st.session_state["last_supabase_error"] = str(exc)


# -------------------- EBAY API --------------------

def ebay_host():
    if EBAY_ENV == "sandbox":
        return "https://api.sandbox.ebay.com"
    return "https://api.ebay.com"


def get_ebay_access_token():

    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError(
            "eBay Client ID or Client Secret is missing."
        )

    cached = st.session_state.get("ebay_token_cache")

    if cached and cached["expires_at"] > time.time():
        return cached["access_token"]

    credentials = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()
    ).decode()

    response = requests.post(
        f"{ebay_host()}/identity/v1/oauth2/token",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {credentials}",
        },
        data={
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope",
        },
        timeout=20,
    )

    if not response.ok:
        raise RuntimeError(
            f"eBay authentication failed: {response.status_code} "
            f"{response.text[:300]}"
        )

    data = response.json()
    token = data.get("access_token")

    if not token:
        raise RuntimeError("eBay returned no access token.")

    st.session_state.ebay_token_cache = {
        "access_token": token,
        "expires_at": time.time() + int(
            data.get("expires_in", 7200)
        ) - 90,
    }

    return token


def extract_image(item):

    image = item.get("image") or {}

    if image.get("imageUrl"):
        return image["imageUrl"]

    for img in item.get("thumbnailImages") or []:
        if img.get("imageUrl"):
            return img["imageUrl"]

    for img in item.get("additionalImages") or []:
        if img.get("imageUrl"):
            return img["imageUrl"]

    return ""


def clean_search_query(prompt):

    query = prompt.strip()

    phrases = [
        r"find\s+",
        r"search\s+for\s+",
        r"search\s+",
        r"show\s+me\s+",
        r"look\s+for\s+",
        r"listings\s+of\s+",
        r"products\s+",
        r"on\s+ebay",
        r"from\s+ebay",
        r"with\s+prices?.*",
        r"with\s+images?.*",
        r"and\s+links?.*",
    ]

    for phrase in phrases:
        query = re.sub(
            phrase, " ", query, flags=re.IGNORECASE
        )

    return re.sub(r"\s+", " ", query).strip(" .,!?")


def search_ebay_listings(query, limit=5):

    if not query.strip():
        return []

    st.session_state.ebay_searches_count += 1

    token = get_ebay_access_token()

    response = requests.get(
        f"{ebay_host()}/buy/browse/v1/item_summary/search",
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACE,
            "Accept": "application/json",
        },
        params={
            "q": query,
            "limit": limit,
        },
        timeout=25,
    )

    if not response.ok:
        raise RuntimeError(
            f"eBay search failed: {response.status_code} "
            f"{response.text[:300]}"
        )

    data = response.json()
    results = []

    for item in data.get("itemSummaries") or []:

        price = item.get("price") or {}

        results.append({
            "title": item.get("title", "Unknown product"),
            "price": price.get("value"),
            "currency": price.get("currency", ""),
            "condition": item.get("condition", "Not specified"),
            "url": item.get("itemWebUrl", ""),
            "image": extract_image(item),
            "seller": (
                item.get("seller") or {}
            ).get("username", ""),
        })

    return results


# -------------------- PRODUCT SEARCH DETECTION --------------------

def looks_like_product_search(text):

    keywords = (
        "ebay", "price", "cost", "buy", "purchase",
        "product", "products", "listing", "search",
        "find", "iphone", "ipad", "macbook", "laptop",
        "samsung", "playstation", "xbox", "camera",
        "headphones", "show me",
    )

    lower = text.lower()

    return any(word in lower for word in keywords)


# -------------------- GEMINI AI --------------------

def make_product_context(products):

    if not products:
        return "No eBay listings were returned."

    lines = []

    for index, item in enumerate(products, 1):

        lines.append(
            f"{index}. {item['title']} | "
            f"Price: {item['price']} {item['currency']} | "
            f"Condition: {item['condition']} | "
            f"URL: {item['url']} | "
            f"Image: {item['image']}"
        )

    return "\n".join(lines)


def ask_gemini(question, product_context=""):

    if not gemini_client:
        raise RuntimeError(gemini_error or "Gemini unavailable.")

    instruction = f"""
You are Nexora AI, a professional enterprise customer support
and commerce assistant.

Company: {st.session_state.company_name}

Company policies:
{st.session_state.company_context}

RULES:
1. Respond in the same language as the customer.
2. Support Somali and English.
3. Be professional, friendly and accurate.
4. Never invent prices, listings, images or URLs.
5. Never pretend an order was tracked.
6. Do not claim a refund or delivery was completed.
7. Use verified eBay information when supplied.
8. Explain clearly when information is unavailable.
9. Use short, organized answers.
10. Represent Nexora AI professionally.
"""

    if product_context:
        instruction += f"""

VERIFIED EBAY DATA:
{product_context}

Use only the supplied listing information.
Do not invent missing product details.
"""

    history = []

    for message in st.session_state.messages[-12:]:
        role = (
            "user" if message["role"] == "user"
            else "model"
        )

        history.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(
                    text=message["content"]
                )],
            )
        )

    history.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=question)],
        )
    )

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction=instruction,
        ),
    )

    answer = getattr(response, "text", None)

    if not answer:
        return "I could not generate a response. Please try again."

    return answer.strip()


# -------------------- PRODUCT DISPLAY --------------------

def render_products(products):

    if not products:
        return

    st.markdown("### 🛍️ Live eBay Product Results")

    for product in products:

        with st.container(border=True):

            col1, col2 = st.columns([1, 2.5])

            with col1:

                if product["image"]:
                    st.image(
                        product["image"],
                        use_container_width=True,
                    )
                else:
                    st.caption("No image returned.")

            with col2:

                st.markdown(f"**{product['title']}**")

                if product["price"] is not None:
                    st.markdown(
                        f"### {product['price']} "
                        f"{product['currency']}"
                    )
                else:
                    st.write("Price unavailable")

                st.write(
                    f"Condition: {product['condition']}"
                )

                if product["seller"]:
                    st.write(
                        f"Seller: {product['seller']}"
                    )

                if product["url"].startswith("https://"):
                    st.link_button(
                        "Open eBay Listing ↗",
                        product["url"],
                        use_container_width=True,
                    )
                else:
                    st.warning(
                        "No verified listing URL returned."
                    )


# -------------------- SIDEBAR --------------------

with st.sidebar:

    st.markdown("# ✨ Nexora AI")
    st.caption("ENTERPRISE INTELLIGENCE PLATFORM")

    st.divider()

    st.markdown("### ⚡ Quick Demos")

    quick_prompt = None

    if st.button(
        "📱 iPhone 16 Pro Max",
        use_container_width=True,
    ):
        quick_prompt = (
            "Find iPhone 16 Pro Max listings on eBay "
            "with actual prices, images and links."
        )

    if st.button(
        "💻 MacBook Pro M3",
        use_container_width=True,
    ):
        quick_prompt = (
            "Find MacBook Pro M3 listings on eBay "
            "with prices, images and links."
        )

    if st.button(
        "🏢 Enterprise Capabilities",
        use_container_width=True,
    ):
        quick_prompt = (
            "Explain how Nexora AI can help a company "
            "with customer support."
        )

    st.divider()

    st.markdown("### 🏢 Client Information")
    st.caption(st.session_state.company_name)

    st.caption(
        f"AI Model: {GEMINI_MODEL}"
    )

    st.caption(
        f"Database: {'Connected' if supabase_client else 'Not connected'}"
    )

    st.caption(
        f"eBay: {EBAY_ENV.upper()}"
    )

    st.divider()

    transcript = "\n\n".join(
        f"{m['role'].upper()}: {m['content']}"
        for m in st.session_state.messages
    )

    st.download_button(
        "📥 Export Chat Report",
        data=transcript,
        file_name="nexora_chat_report.txt",
        mime="text/plain",
        use_container_width=True,
    )

    if st.button(
        "🗑️ Reset Conversation",
        use_container_width=True,
    ):
        st.session_state.messages = []
        st.rerun()


# -------------------- HEADER --------------------

with st.container(border=True):

    left, right = st.columns([4, 1])

    with left:
        st.title("✨ Nexora AI")
        st.caption(
            "Enterprise Support • Intelligent Commerce • "
            "Multilingual AI"
        )

    with right:
        st.success("● Online")


if gemini_error:
    st.error(f"AI connection issue: {gemini_error}")


# -------------------- NAVIGATION --------------------

tab_chat, tab_analytics, tab_settings = st.tabs([
    "💬 AI Support & Commerce",
    "📊 Enterprise Analytics",
    "🏢 Company Settings",
])


# -------------------- CHAT --------------------

with tab_chat:

    if not st.session_state.messages:

        st.markdown("### Welcome to Nexora AI ✨")
        st.write(
            "Your intelligent business assistant is ready."
        )

        a, b, c = st.columns(3)

        with a:
            st.info(
                "🛍️ **eBay Commerce**\n\n"
                "Search products and view actual listings."
            )

        with b:
            st.info(
                "🌍 **Multilingual AI**\n\n"
                "Communicate with customers in their language."
            )

        with c:
            st.info(
                "🏢 **Enterprise Support**\n\n"
                "Assist customers with business questions."
            )

    for message in st.session_state.messages:

        with st.chat_message(
            message["role"],
            avatar=(
                "✨" if message["role"] == "assistant"
                else "👤"
            ),
        ):

            st.markdown(message["content"])

            if message.get("products"):
                render_products(message["products"])


# -------------------- ANALYTICS --------------------

with tab_analytics:

    user_count = sum(
        1 for m in st.session_state.messages
        if m["role"] == "user"
    )

    cloud_count = sum(
        1 for log in st.session_state.local_logs
        if log["Status"] == "Saved to cloud"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Chat Inquiries",
        user_count,
    )

    col2.metric(
        "eBay Searches",
        st.session_state.ebay_searches_count,
    )

    col3.metric(
        "Cloud Saved",
        cloud_count,
    )

    st.divider()

    st.markdown("### 📋 Customer Interaction Logs")

    if supabase_client:

        try:
            result = (
                supabase_client.table("nexora_logs")
                .select(
                    "created_at, company_name, user_query"
                )
                .order("created_at", desc=True)
                .limit(30)
                .execute()
            )

            if result.data:
                st.dataframe(
                    result.data,
                    use_container_width=True,
                )
            else:
                st.info("No cloud logs available yet.")

        except Exception as exc:
            st.warning(
                "Database read failed. Check table and RLS policies."
            )
            st.code(str(exc))

    else:

        st.info(
            "Cloud database is not connected. "
            "Showing current session logs."
        )

        if st.session_state.local_logs:
            st.dataframe(
                st.session_state.local_logs,
                use_container_width=True,
            )

    if st.session_state.get("last_supabase_error"):
        st.caption("Latest database error")
        st.code(st.session_state.last_supabase_error)


# -------------------- COMPANY SETTINGS --------------------

with tab_settings:

    st.markdown("### 🏢 Company Configuration")

    with st.form("company_settings_form"):

        new_name = st.text_input(
            "Company Name",
            value=st.session_state.company_name,
        )

        new_context = st.text_area(
            "Company Knowledge & Support Policies",
            value=st.session_state.company_context,
            height=180,
        )

        submitted = st.form_submit_button(
            "💾 Save Company Settings",
            use_container_width=True,
        )

    if submitted:

        st.session_state.company_name = (
            new_name.strip() or "Nexora Enterprise"
        )

        st.session_state.company_context = (
            new_context.strip()
        )

        st.success(
            "Company settings updated for this session."
        )

        st.rerun()


# -------------------- INPUT PROCESSING --------------------

user_input = st.chat_input(
    "Message Nexora AI or search eBay products..."
)

prompt = quick_prompt or user_input

if prompt:

    st.session_state.messages.append({
        "role": "user",
        "content": prompt,
        "products": [],
    })

    products = []
    answer = ""

    try:

        with tab_chat:

            with st.chat_message(
                "assistant",
                with st.chat_message(
    "assistant",
    avatar="✨",
):
