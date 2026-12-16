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
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")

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
        "Respond in the same language as the customer. Be professional, clear, "
        "and honest. Never invent order status, refunds, delivery updates, "
        "prices, product listings, image URLs, or purchase links. "
        "An order can only be tracked if an actual order-management integration "
        "is connected; if it is not, ask the customer to contact the store's "
        "verified support channel. "
        "When eBay data is supplied, summarize only that data and clearly say "
        "if an image or URL was not returned."
    )

    prompt = question
    if product_context:
        prompt += (
            "\n\nVerified eBay API results for this request:\n"
            + product_context
        )

    response = st.session_state.gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.3,
        ),
    )
    text = getattr(response, "text", None)
    return text.strip() if text else "I could not generate a response. Please try again."


# ---- UI helpers ----
def render_products(products: list[dict]) -> None:
    if not products:
        return

    st.markdown("#### 🛍️ eBay listings returned by the API")
    for product in products:
        with st.container(border=True):
            col_image, col_details = st.columns([1, 3])
            with col_image:
                if product.get("image"):
                    st.image(product["image"], use_container_width=True)
                else:
                    st.caption("No image URL returned by eBay.")
            with col_details:
                st.markdown(f"**{product['title']}**")
                price_text = (
                    f"{product['price']} {product['currency']}"
                    if product.get("price") is not None
                    else "Price not supplied"
                )
                st.write(f"**Price:** {price_text}")
                st.write(f"**Condition:** {product.get('condition') or 'Not specified'}")
                if product.get("seller"):
                    st.write(f"**Seller:** {product['seller']}")
                if product.get("url", "").startswith("https://"):
                    st.markdown(f"[Open actual eBay listing]({product['url']})")
                else:
                    st.warning("eBay did not return a purchase URL for this listing.")


# ---- Sidebar ----
with st.sidebar:
    st.title("✨ Nexora AI")
    st.caption("ENTERPRISE SAAS PLATFORM")
    st.divider()
    st.subheader("⚡ Quick Demos")

    quick_prompt = None
    if st.button("📱 iPhone 16 Pro Max Pricing", use_container_width=True):
        quick_prompt = "Find iPhone 16 Pro Max listings on eBay with prices, condition, images and links."
    if st.button("💻 MacBook Pro M3 Deals", use_container_width=True):
        quick_prompt = "Find MacBook Pro M3 listings on eBay with prices, condition, images and links."
    if st.button("🤝 Enterprise Capabilities", use_container_width=True):
        quick_prompt = "How can Nexora AI help our company's customer support?"

    st.divider()
    transcript = "\n\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in st.session_state.messages
    )
    st.download_button(
        "📥 Export Chat Report",
        data=transcript,
        file_name=f"nexora_{dt.date.today()}.txt",
        mime="text/plain",
        use_container_width=True,
    )

    if st.button("🗑️ Reset Chat", use_container_width=True):
        st.session_state.messages = [{
            "role": "assistant",
            "content": (
                f"Welcome to **{st.session_state.company_name}** powered by "
                "**Nexora AI** ✨"
            ),
            "products": [],
        }]
        st.rerun()

    st.divider()
    st.caption(f"🏢 **Client:** {st.session_state.company_name}")
    st.caption(f"☁️ **Database client:** {'Initialized' if supabase_client else 'Not initialized'}")
    st.caption(f"🛍️ **eBay environment:** {EBAY_ENV.upper()}")


# ---- Header ----
with st.container(border=True):
    col_title, col_status = st.columns([4, 1])
    with col_title:
        st.subheader(f"✨ {st.session_state.company_name}")
        st.caption("Powered by Nexora AI • Enterprise Support & eBay Marketplace")
    with col_status:
        st.success("● Online")


tab_chat, tab_analytics, tab_settings = st.tabs([
    "💬 AI Support & Commerce",
    "📊 Enterprise Analytics",
    "🏢 Company Settings",
])


# ---- Chat ----
with tab_chat:
    if len(st.session_state.messages) == 1:
        a, b, c = st.columns(3)
        with a:
            with st.container(border=True):
                st.markdown("**🛍️ eBay Product Search**\n\nSearch listings and display API-returned details.")
        with b:
            with st.container(border=True):
                st.markdown("**🏢 Company Branding**\n\nSet a company name and approved support context.")
        with c:
            with st.container(border=True):
                st.markdown("**🌍 Multilingual Support**\n\nRespond in the language used by the customer.")

    chat_box = st.container()
    with chat_box:
        for message in st.session_state.messages:
            with st.chat_message(
                message["role"],
                avatar="✨" if message["role"] == "assistant" else "👤",
            ):
                st.markdown(message["content"])
                if message.get("products"):
                    render_products(message["products"])


# ---- Analytics ----
with tab_analytics:
    user_count = sum(1 for m in st.session_state.messages if m["role"] == "user")
    col1, col2, col3 = st.columns(3)
    col1.metric("Current chat inquiries", user_count)
    col2.metric("eBay searches this session", st.session_state.ebay_searches_count)
    col3.metric("Hosting", "Render / Streamlit")

    st.divider()
    st.markdown("#### 📋 Customer Interaction Logs")

    if supabase_client:
        try:
            result = (
                supabase_client.table("nexora_logs")
                .select("created_at, company_name, user_query")
                .order("created_at", desc=True)
                .limit(20)
                .execute()
            )
            if result.data:
                st.dataframe(result.data, use_container_width=True)
            else:
                st.info("No saved cloud logs yet.")
        except Exception as exc:
            st.warning(
                "Supabase client was initialized, but reading nexora_logs failed. "
                "Check the table name, columns and Row Level Security policies."
            )
            st.code(str(exc))
    else:
        st.info("Supabase is not initialized. Local logs are shown for this session.")
        if st.session_state.local_logs:
            st.dataframe(st.session_state.local_logs, use_container_width=True)

    if st.session_state.get("last_supabase_error"):
        st.caption("Most recent Supabase save error:")
        st.code(st.session_state.last_supabase_error)


# ---- Company settings ----
with tab_settings:
    with st.form("company_settings_form"):
        new_name = st.text_input(
            "Client Company Name",
            value=st.session_state.company_name,
        )
        new_context = st.text_area(
            "Company Knowledge Base & Policies",
            value=st.session_state.company_context,
            height=150,
        )
        submitted = st.form_submit_button("💾 Save & Apply Branding")

    if submitted:
        st.session_state.company_name = new_name.strip() or "Nexora Enterprise"
        st.session_state.company_context = new_context.strip()
        st.session_state.messages = [{
            "role": "assistant",
            "content": (
                f"Welcome to **{st.session_state.company_name}** powered by "
                "**Nexora AI** ✨"
            ),
            "products": [],
        }]
        st.success("Company settings updated for this session.")
        st.rerun()


# ---- Input handling ----
user_input = st.chat_input(
    f"Message {st.session_state.company_name} or search eBay products..."
)
prompt = quick_prompt or user_input

if prompt:
    st.session_state.messages.append({
        "role": "user",
        "content": prompt,
        "products": [],
    })

    with tab_chat:
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="✨"):
            products = []
            product_context = ""
            try:
                if looks_like_product_search(prompt):
                    with st.spinner("Searching eBay listings..."):
                        products = search_ebay_listings(prompt, limit=5)
                    product_context = make_product_context(products)

                with st.spinner("Nexora AI is preparing a response..."):
                    answer = ask_gemini(prompt, product_context)

                st.markdown(answer)
                if products:
                    render_products(products)
                elif looks_like_product_search(prompt):
                    st.info("No matching eBay listings were returned for this search.")

            except requests.RequestException as exc:
                answer = (
                    "I could not reach the eBay service right now. "
                    "Please try again shortly."
                )
                st.error(f"Network/API connection error: {exc}")
                st.markdown(answer)
            except Exception as exc:
                answer = (
                    "I encountered a technical issue while processing that request. "
                    "Please try again or contact the administrator."
                )
                st.error(f"Technical error: {exc}")
                st.markdown(answer)

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "products": products,
    })
    save_in
