
import base64
import datetime as dt
import os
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
# NEXORA AI — ENTERPRISE SUPPORT & EBAY COMMERCE
# ============================================================

st.set_page_config(
    page_title="Nexora AI | Enterprise",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
#MainMenu, footer {visibility:hidden;}
header {background:transparent !important;}
.stApp {
    background: radial-gradient(circle at top right, #202052 0%,
    #090d16 55%, #04060b 100%);
    color:#f8fafc;
}
.block-container {padding-top:1.2rem; max-width:1200px;}
[data-testid="stSidebar"] {
    background:rgba(15,23,42,.97);
    border-right:1px solid rgba(99,102,241,.28);
}
[data-testid="stChatMessage"] {
    background:rgba(15,23,42,.82);
    border:1px solid rgba(129,140,248,.25);
    border-radius:16px;
    padding:1rem;
}
.stButton button, .stDownloadButton button {
    border-radius:10px;
}
</style>
""", unsafe_allow_html=True)


# -------------------- SECRETS --------------------

def get_secret(name: str, default: str = "") -> str:
    value = None
    try:
        value = st.secrets.get(name)
    except Exception:
        pass

    if value is None or str(value).strip() == "":
        value = os.getenv(name, default)

    if value is None:
        return default

    return str(value).replace("\n", "").replace("\r", "").strip()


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
    st.error("GEMINI_API_KEY is missing. Add it in Streamlit Secrets.")
    st.stop()


# -------------------- SESSION STATE --------------------

defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": (
        "You are a professional customer support assistant. "
        "Use only approved company information. Never invent order "
        "status, refunds, delivery updates or company policies."
    ),
    "messages": [],
    "local_logs": [],
    "ebay_searches_count": 0,
    "ebay_token_cache": None,
    "last_app_error": "",
    "last_supabase_error": "",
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
            "How can I help you today?"
        ),
        "products": [],
    }]


# -------------------- GEMINI CLIENT --------------------

try:
    if "gemini_client" not in st.session_state:
        st.session_state.gemini_client = genai.Client(
            api_key=GEMINI_API_KEY
        )
except Exception as exc:
    st.error(f"Gemini initialization failed: {exc}")
    st.stop()


# -------------------- SUPABASE --------------------

supabase_client = None
supabase_init_error = ""

if SUPABASE_URL and SUPABASE_KEY and create_client:
    try:
        supabase_client = create_client(
            SUPABASE_URL,
            SUPABASE_KEY,
        )
    except Exception as exc:
        supabase_init_error = str(exc)
elif not create_client:
    supabase_init_error = "Install the supabase package."
else:
    supabase_init_error = "Supabase URL or anon key is missing."


def save_interaction(question: str, answer: str) -> None:
    row = {
        "company_name": st.session_state.company_name,
        "user_query": question,
        "ai_response": answer,
    }

    st.session_state.local_logs.insert(0, {
        "Time": dt.datetime.now(
            dt.timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "Company": st.session_state.company_name,
        "Query": question[:120],
        "Status": "Saved locally",
    })

    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert(row).execute()
            st.session_state.local_logs[0]["Status"] = "Saved to Supabase"
        except Exception as exc:
            st.session_state.local_logs[0]["Status"] = "Cloud save failed"
            st.session_state.last_supabase_error = str(exc)


# -------------------- EBAY API --------------------

def ebay_host() -> str:
    if EBAY_ENV == "sandbox":
        return "https://api.sandbox.ebay.com"
    return "https://api.ebay.com"


def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError(
            "eBay credentials are missing. Add EBAY_CLIENT_ID "
            "and EBAY_CLIENT_SECRET."
        )

    cached = st.session_state.get("ebay_token_cache")

    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

    credentials = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode("utf-8")
    ).decode("ascii")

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
        timeout=15,
    )

    if not response.ok:
        raise RuntimeError(
            f"eBay authentication failed: {response.status_code} "
            f"{response.text[:300]}"
        )

    data = response.json()
    token = data.get("access_token")

    if not token:
        raise RuntimeError("eBay did not return an access token.")

    expires = int(data.get("expires_in", 7200))

    st.session_state.ebay_token_cache = {
        "access_token": token,
        "expires_at": time.time() + max(expires - 90, 60),
    }

    return token


def extract_image(item: dict) -> str:
    image = item.get("image") or {}

    if image.get("imageUrl"):
        return image["imageUrl"]

    for image_item in item.get("thumbnailImages") or []:
        if image_item.get("imageUrl"):
            return image_item["imageUrl"]

    for image_item in item.get("additionalImages") or []:
        if image_item.get("imageUrl"):
            return image_item["imageUrl"]

    return ""


def search_ebay_listings(
    query: str,
    limit: int = 5,
) -> list[dict[str, Any]]:

    if not query.strip():
        return []

    token = get_ebay_access_token()

    response = requests.get(
        f"{ebay_host()}/buy/browse/v1/item_summary/search",
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACE,
            "Accept": "application/json",
        },
        params={
            "q": query.strip()[:100],
            "limit": min(max(int(limit), 1), 10),
        },
        timeout=20,
    )

    if not response.ok:
        raise RuntimeError(
            f"eBay search failed: {response.status_code} "
            f"{response.text[:300]}"
        )

    data = response.json()
    items = data.get("itemSummaries") or []
    results = []

    for item in items:
        price = item.get("price") or {}

        results.append({
            "title": item.get("title") or "Untitled listing",
            "price": price.get("value"),
            "currency": price.get("currency") or "",
            "condition": (
                item.get("condition")
                or item.get("conditionId")
                or "Not specified"
            ),
            "url": item.get("itemWebUrl") or "",
            "image": extract_image(item),
            "seller": (item.get("seller") or {}).get("username", ""),
        })

    st.session_state.ebay_searches_count += 1
    return results


def looks_like_product_search(text: str) -> bool:
    words = (
        "ebay", "price", "prices", "cost", "buy", "purchase",
        "listing", "product", "products", "search", "find",
        "iphone", "ipad", "macbook", "laptop", "phone",
        "samsung", "playstation", "xbox", "camera",
        "headphones", "show me", "qiime", "alaab",
        "telefoon", "mobile", "computer",
    )

    lower = text.lower()
    return any(word in lower for word in words)


def make_product_context(products: list[dict]) -> str:
    if not products:
        return "The eBay API returned no matching listings."

    lines = []

    for number, item in enumerate(products, 1):
        lines.append(
            f"{number}. {item['title']} | "
            f"Price: {item['price']} {item['currency']} | "
            f"Condition: {item['condition']} | "
            f"URL: {item['url'] or 'Not returned'} | "
            f"Image: {item['image'] or 'Not returned'}"
        )

    return "\n".join(lines)


# -------------------- GEMINI AI --------------------

def ask_gemini(
    question: str,
    product_context: str = "",
) -> str:

    system_instruction = (
        f"You are Nexora AI, representing "
        f"{st.session_state.company_name}. "
        f"Company policies: {st.session_state.company_context}\n\n"
        "Respond in the same language as the customer. "
        "Support Somali and English. Be fast, professional, "
        "friendly and concise. Give useful answers without "
        "unnecessary long introductions. "
        "Never invent prices, products, order status, tracking, "
        "refunds, delivery updates, URLs or images. "
        "Only use verified eBay results supplied in the conversation. "
        "If no order-management integration is connected, explain "
        "that order tracking is not available in this demo."
    )

    history = []

    for message in st.session_state.messages[-9:-1]:
        role = "model" if message["role"] == "assistant" else "user"
        history.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=message["content"])],
            )
        )

    current_prompt = question

    if product_context:
        current_prompt += (
            "\n\nVerified eBay API results:\n" + product_context
        )

    history.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=current_prompt)],
        )
    )

    response = st.session_state.gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.2,
            max_output_tokens=600,
        ),
    )

    answer = getattr(response, "text", None)

    if answer:
        return answer.strip()

    return "I could not generate a response. Please try again."


# -------------------- PRODUCT DISPLAY --------------------

def render_products(products: list[dict]) -> None:
    if not products:
        return

    st.markdown("#### 🛍️ eBay Product Results")

    for product in products:
        with st.container(border=True):
            image_col, detail_col = st.columns([1, 3])

            with image_col:
                if product.get("image"):
                    st.image(
                        product["image"],
                        use_container_width=True,
                    )
                else:
                    st.caption("No image supplied by eBay.")

            with detail_col:
                st.markdown(f"**{product['title']}**")

                if product.get("price") is not None:
                    st.write(
                        f"**Price:** {product['price']} "
                        f"{product['currency']}"
                    )
                else:
                    st.write("**Price:** Not supplied")

                st.write(
                    f"**Condition:** {product.get('condition')}"
                )

                if product.get("seller"):
                    st.write(f"**Seller:** {product['seller']}")

                url = product.get("url", "")

                if url.startswith("https://"):
                    st.markdown(
                        f"[Open actual eBay listing]({url})"
                    )
                else:
                    st.caption("No listing link supplied by eBay.")


# -------------------- SIDEBAR --------------------

quick_prompt = None

with st.sidebar:
    st.title("✨ Nexora AI")
    st.caption("ENTERPRISE SUPPORT & COMMERCE")
    st.divider()

    st.subheader("⚡ Quick Demos")

    if st.button("📱 iPhone 16 Pro Max", use_container_width=True):
        quick_prompt = (
            "Find iPhone 16 Pro Max on eBay with prices, images and listing links."
        )

    if st.button("💻 MacBook Pro", use_container_width=True):
        quick_prompt = (
            "Find MacBook Pro listings on eBay with prices, images and links."
        )

    if st.button("🤝 Enterprise Capabilities", use_container_width=True):
        quick_prompt = (
            "Explain how Nexora AI can help a large company's customer support."
        )

    st.divider()

    transcript = "\n\n".join(
        f"{m['role'].upper()}: {m['content']}"
        for m in st.session_state.messages
    )

    st.download_button(
        "📥 Export Chat Report",
        data=transcript,
        file_name=f"nexora_report_{dt.date.today()}.txt",
        mime="text/plain",
        use_container_width=True,
    )

    if st.button("🗑️ Reset Chat", use_container_width=True):
        st.session_state.messages = [{
            "role": "assistant",
            "content": (
                f"Welcome to **{st.session_state.company_name}** "
                "powered by **Nexora AI** ✨"
            ),
            "products": [],
        }]
        st.rerun()

    st.divider()
    st.caption(f"🏢 Client: {st.session_state.company_name}")
    st.caption(
        f"☁️ Database: "
        f"{'Connected' if supabase_client else 'Not connected'}"
    )
    st.caption(f"🛍️ eBay: {EBAY_ENV.upper()}")


# -------------------- HEADER --------------------

with st.container(border=True):
    title_col, status_col = st.columns([4, 1])

    with title_col:
        st.subheader(f"✨ {st.session_state.company_name}")
        st.caption(
            "Powered by Nexora AI • Enterprise Support & eBay Marketplace"
        )

    with status_col:
        st.success("● Online")


# -------------------- MAIN TABS --------------------

tab_chat, tab_analytics, tab_settings = st.tabs([
    "💬 AI Support & Commerce",
    "📊 Enterprise Analytics",
    "🏢 Company Settings",
])


# -------------------- CHAT DISPLAY --------------------

with tab_chat:
    if len(st.session_state.messages) == 1:
        col1, col2, col3 = st.columns(3)

        with col1:
            with st.container(border=True):
                st.markdown(
                    "**🛍️ Product Search**\n\n"
                    "Search eBay listings and display returned prices and images."
                )

        with col2:
            with st.container(border=True):
                st.markdown(
                    "**🏢 Company Support**\n\n"
                    "Configure company name and approved support information."
                )

        with col3:
            with st.container(border=True):
                st.markdown(
                    "**🌍 Multilingual AI**\n\n"
                    "Communicate in the customer's language."
                )

    for message in st.session_state.messages:
        with st.chat_message(
            message["role"],
            avatar="✨" if message["role"] == "assistant" else "👤",
        ):
            st.markdown(message["content"])

            if message.get("products"):
                render_products(message["products"])


# -------------------- ANALYTICS --------------------

with tab_analytics:
    user_count = sum(
        1 for message in st.session_state.messages
        if message["role"] == "user"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Chat inquiries", user_count)
    col2.metric(
        "eBay searches",
        st.session_state.ebay_searches_count,
    )
    col3.metric("AI model", GEMINI_MODEL)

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
                st.dataframe(
                    result.data,
                    use_container_width=True,
                )
            else:
                st.info("No cloud logs have been saved yet.")

        except Exception as exc:
            st.warning(
                "Could not read Supabase logs. Check the table "
                "and Row Level Security settings."
            )
            st.code(str(exc))

    else:
        st.info(
            "Supabase is not connected. Showing this session's local logs."
        )

        if st.session_state.local_logs:
            st.dataframe(
                st.session_state.local_logs,
                use_container_width=True,
            )

    if supabase_init_error:
        st.caption(f"Database information: {supabase_init_error}")

    if st.session_state.last_supabase_error:
        st.caption("Latest Supabase error:")
        st.code(st.session_state.last_supabase_error)

    if st.session_state.last_app_error:
        st.caption("Latest application error:")
        st.code(st.session_state.last_app_error)


# -------------------- COMPANY SETTINGS --------------------

with tab_settings:
    with st.form("company_settings_form"):
        new_name = st.text_input(
            "Client Company Name",
            value=st.session_state.company_name,
        )

        new_context = st.text_area(
            "Company Knowledge Base & Policies",
            value=st.session_state.company_context,
            height=160,
        )

        submitted = st.form_submit_button(
            "💾 Save & Apply Settings"
        )

    if submitted:
        st.session_state.company_name = (
            new_name.strip() or "Nexora Enterprise"
        )

        st.session_state.company_context = new_context.strip()

        st.session_state.messages = [{
            "role": "assistant",
            "content": (
                f"Welcome to **{st.session_state.company_name}** "
                "powered by **Nexora AI** ✨"
            ),
            "products": [],
        }]

        st.success("Company settings updated for this session.")
        st.rerun()


# -------------------- CHAT INPUT & RESPONSE --------------------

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

    
    products = []
    product_context = ""

    try:
        if looks_like_product_search(prompt):
            with st.spinner("Searching eBay..."):
                products = search_ebay_listings(
                    prompt,
                    limit=5,
                )

            product_context = make_product_context(products)

        with st.spinner("Nexora AI is responding..."):
            answer = ask_gemini(prompt, product_context)

    except Exception as exc:
        st.error(f"Nexora AI Error: {type(exc).__name__}: {exc}")
        answer = "Waan ka xumahay, cilad ayaa dhacday."
        st.session_state.last_app_error = str(exc)

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "products": products,
    })

    save_interaction(prompt, answer)
    st.rerun()
        
