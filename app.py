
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


# ==========================================================
# NEXORA AI — ENTERPRISE SUPPORT & COMMERCE
# ==========================================================

st.set_page_config(
    page_title="Nexora AI | Enterprise",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}
.stApp {
    background:
      radial-gradient(ellipse at 15% 0%, #20265b 0%, transparent 38%),
      linear-gradient(135deg, #080d19 0%, #10172a 55%, #090d18 100%);
    color: #f8fafc;
}
.block-container {
    max-width: 1250px;
    padding-top: 1.5rem;
    padding-bottom: 3rem;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #101a31, #080e1b);
    border-right: 1px solid rgba(129,140,248,.2);
}
[data-testid="stChatMessage"] {
    background: rgba(23, 34, 58, .82);
    border: 1px solid rgba(129,140,248,.22);
    border-radius: 17px;
    padding: 1rem;
}
.stButton button, .stDownloadButton button,
.stFormSubmitButton button {
    border-radius: 12px;
    min-height: 2.7rem;
    font-weight: 600;
}
.stButton button[kind="primary"],
.stFormSubmitButton button[kind="primary"] {
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    border: 0;
}
[data-testid="stMetric"] {
    background: rgba(30,41,70,.72);
    border: 1px solid rgba(129,140,248,.2);
    border-radius: 15px;
    padding: 15px;
}
.nexora-hero {
    background: linear-gradient(120deg, rgba(49,46,129,.55),
      rgba(30,41,59,.72));
    border: 1px solid rgba(129,140,248,.35);
    border-radius: 22px;
    padding: 25px;
    margin-bottom: 18px;
}
.nexora-small {
    color: #a5b4fc;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 2px;
}
.nexora-title {
    font-size: 32px;
    font-weight: 800;
    margin: 5px 0;
}
.nexora-subtitle {
    color: #cbd5e1;
    font-size: 14px;
}
div[data-testid="stTabs"] button {
    font-weight: 600;
}
</style>
""", unsafe_allow_html=True)


# -------------------- CONFIGURATION --------------------

def get_secret(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name, default)
    except Exception:
        value = os.getenv(name, default)

    if value is None:
        return default

    return str(value).strip()


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")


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
        "Use only the company information provided. "
        "Never invent order status, refunds, delivery updates, "
        "prices, or company policies."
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
            f"Welcome to **{st.session_state.company_name}** ✨\n\n"
            "I'm Nexora AI. How can I help you today?"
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

if not create_client:
    supabase_init_error = "Install the supabase package."
elif not SUPABASE_URL or not SUPABASE_KEY:
    supabase_init_error = "Supabase URL or anon key is missing."
else:
    try:
        supabase_client = create_client(
            SUPABASE_URL,
            SUPABASE_KEY,
        )
    except Exception as exc:
        supabase_init_error = str(exc)


def save_interaction(question: str, answer: str) -> None:
    log_item = {
        "Time": dt.datetime.now(dt.timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        ),
        "Company": st.session_state.company_name,
        "Query": question[:120],
        "Status": "Saved locally",
    }

    st.session_state.local_logs.insert(0, log_item)

    if supabase_client:
        try:
            row = {
                "company_name": st.session_state.company_name,
                "user_query": question,
                "ai_response": answer,
            }
            supabase_client.table("nexora_logs").insert(row).execute()
            log_item["Status"] = "Saved to Supabase"
            st.session_state.last_supabase_error = ""
        except Exception as exc:
            log_item["Status"] = "Cloud save failed"
            st.session_state.last_supabase_error = str(exc)


# -------------------- EBAY COMMERCE --------------------

def ebay_host() -> str:
    if EBAY_ENV == "sandbox":
        return "https://api.sandbox.ebay.com"
    return "https://api.ebay.com"


def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError(
            "eBay credentials are missing. Add EBAY_CLIENT_ID "
            "and EBAY_CLIENT_SECRET in Streamlit Secrets."
        )

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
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
            f"{response.text[:250]}"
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

    for group in (
        item.get("thumbnailImages") or [],
        item.get("additionalImages") or [],
    ):
        for image_item in group:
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
            f"{response.text[:250]}"
        )

    items = response.json().get("itemSummaries") or []
    results = []

    for item in items:
        price = item.get("price") or {}
        results.append({
            "title": item.get("title") or "Untitled listing",
            "price": price.get("value"),
            "currency": price.get("currency") or "",
            "condition": item.get("condition") or "Not specified",
            "url": item.get("itemWebUrl") or "",
            "image": extract_image(item),
            "seller": (item.get("seller") or {}).get("username", ""),
        })

    st.session_state.ebay_searches_count += 1
    return results


def looks_like_product_search(text: str) -> bool:
    lower = text.lower()

    keywords = (
        "ebay", "find me", "show me", "search for",
        "product", "products", "buy", "purchase",
        "iphone", "ipad", "macbook", "laptop",
        "samsung", "playstation", "xbox", "camera",
        "headphones", "telefoon", "mobile", "computer",
        "alaab", "qiime", "raadi", "ii raadi",
        "alaab", "qiimaha",
    )

    return any(word in lower for word in keywords)


def make_product_context(products: list[dict]) -> str:
    if not products:
        return "No matching eBay listings were returned."

    lines = []
    for number, item in enumerate(products, 1):
        lines.append(
            f"{number}. {item['title']} | "
            f"Price: {item['price']} {item['currency']} | "
            f"Condition: {item['condition']} | "
            f"Listing: {item['url'] or 'Not supplied'}"
        )

    return "\n".join(lines)


# -------------------- GEMINI RESPONSE --------------------

def ask_gemini(
    question: str,
    product_context: str = "",
) -> str:
    system_instruction = (
        f"You are Nexora AI, the professional customer support "
        f"assistant for {st.session_state.company_name}.\n\n"
        f"Company information and policies:\n"
        f"{st.session_state.company_context}\n\n"
        "LANGUAGE: Reply in the same language as the customer. "
        "Support Somali and English. If the customer writes Somali, "
        "answer in clear, natural Somali.\n"
        "STYLE: Be fast, friendly, accurate and concise. "
        "Answer the actual question directly. Avoid long introductions.\n"
        "ACCURACY: Never invent product prices, order status, tracking, "
        "refunds, delivery updates, URLs, images or company policies. "
        "If information is unavailable, say so clearly.\n"
        "COMMERCE: Use only the eBay results supplied in the current "
        "message. Do not claim an order or purchase has been completed.\n"
        "LIMITS: This demo does not have a real order-management system. "
        "Do not pretend to access customer accounts or private records."
    )

    history = []

    for message in st.session_state.messages[-9:-1]:
        role = "model" if message["role"] == "assistant" else "user"
        history.append(
            types.Content(
                role=role,
                parts=[
                    types.Part.from_text(text=message["content"])
                ],
            )
        )

    current_prompt = question.strip()

    if product_context:
        current_prompt += (
            "\n\nVerified eBay search results:\n"
            + product_context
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
            temperature=0.3,
            max_output_tokens=600,
        ),
    )

    answer = getattr(response, "text", None)

    if answer and answer.strip():
        return answer.strip()

    raise RuntimeError(
        "Gemini returned an empty response. Check the model and API access."
    )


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
                    st.caption("No image supplied")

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
                    st.markdown(f"[Open eBay listing]({url})")


# -------------------- SIDEBAR --------------------

quick_prompt = None

with st.sidebar:
    st.markdown("## ✨ Nexora AI")
    st.caption("ENTERPRISE AI PLATFORM")
    st.divider()

    st.markdown("### ⚡ Quick Demos")

    if st.button("🤝 Enterprise Capabilities", use_container_width=True):
        quick_prompt = (
            "Explain how Nexora AI can help a large company's "
            "customer support team."
        )

    if st.button("🌍 Somali Support Demo", use_container_width=True):
        quick_prompt = (
            "Asc, ii sharax adeegyada aad macaamiisha u qaban karto."
        )

    if st.button("🛍️ eBay Product Demo", use_container_width=True):
        quick_prompt = "Find iPhone 16 Pro Max on eBay with prices and links."

    st.divider()

    if st.button("🗑️ Reset Conversation", use_container_width=True):
        st.session_state.messages = [{
            "role": "assistant",
            "content": (
                f"Welcome to **{st.session_state.company_name}** ✨\n\n"
                "How can I help you today?"
            ),
            "products": [],
        }]
        st.rerun()

    transcript = "\n\n".join(
        f"{m['role'].upper()}: {m['content']}"
        for m in st.session_state.messages
    )

    st.download_button(
        "📥 Export Chat",
        data=transcript,
        file_name="nexora_chat_report.txt",
        mime="text/plain",
        use_container_width=True,
    )

    st.divider()
    st.caption(f"🏢 Client: {st.session_state.company_name}")
    st.caption(
        "☁️ Supabase: "
        + ("Connected" if supabase_client else "Not connected")
    )
    st.caption(f"🛍️ eBay: {EBAY_ENV.upper()}")


# -------------------- HEADER --------------------

st.markdown(
    f"""
    <div class="nexora-hero">
      <div class="nexora-small">ENTERPRISE AI PLATFORM</div>
      <div class="nexora-title">✨ {st.session_state.company_name}</div>
      <div class="nexora-subtitle">
        Intelligent Customer Support · Multilingual AI · eBay Commerce
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

status_col, model_col, database_col = st.columns(3)

with status_col:
    st.success("● Application Online")

with model_col:
    st.info(f"AI Model: {GEMINI_MODEL}")

with database_col:
    if supabase_client:
        st.success("Database Connected")
    else:
        st.warning("Database Not Connected")


# -------------------- MAIN TABS --------------------

tab_chat, tab_analytics, tab_settings = st.tabs([
    "💬 AI Support & Commerce",
    "📊 Enterprise Analytics",
    "🏢 Company Settings",
])


# -------------------- CHAT --------------------

with tab_chat:
    st.markdown("### 💬 Customer Conversation")
    st.caption(
        "Ask a question in Somali or English, or try one of the demos."
    )

    for message in st.session_state.messages:
        with st.chat_message(
            message["role"],
            avatar="✨" if message["role"] == "assistant" else "👤",
        ):
            st.markdown(message["content"])

            if message.get("products"):
                render_products(message["products"])

    user_input = st.chat_input(
        f"Message {st.session_state.company_name}..."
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

            st.session_state.last_app_error = ""

        except Exception as exc:
            st.session_state.last_app_error = (
                f"{type(exc).__name__}: {exc}"
            )
            st.error(
                f"Nexora AI Error: {type(exc).__name__}: {exc}"
            )
            answer = (
                "Waan ka xumahay, cilad ayaa dhacday. "
                "Fadlan mar kale isku day."
            )

        st.session_state.messages.append({
            "role": "assistant",
            "content": answer,
            "products": products,
        })

        save_interaction(prompt, answer)
        st.rerun()


# -------------------- ANALYTICS --------------------

with tab_analytics:
    total_questions = sum(
        1 for message in st.session_state.messages
        if message["role"] == "user"
    )

    total_answers = sum(
        1 for message in st.session_state.messages
        if message["role"] == "assistant"
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("Customer Questions", total_questions)
    col2.metric("AI Responses", total_answers)
    col3.metric(
        "eBay Searches",
        st.session_state.ebay_searches_count,
    )

    st.divider()
    st.markdown("### 📋 Customer Interaction Logs")

    if st.session_state.local_logs:
        st.dataframe(
            st.session_state.local_logs,
            use_container_width=True,
        )
    else:
        st.info("No customer interactions recorded yet.")

    if supabase_init_error:
        st.caption(f"Database information: {supabase_init_error}")

    if st.session_state.last_supabase_error:
        st.warning("Latest Supabase save error:")
        st.code(st.session_state.last_supabase_error)

    if st.session_state.last_app_error:
        st.warning("Latest AI application error:")
        st.code(st.session_state.last_app_error)


# -------------------- COMPANY SETTINGS --------------------


# -------------------- COMPANY SETTINGS --------------------

with tab_settings:
    st.markdown("### 🏢 Company Configuration")
    st.caption(
        "Set the company name and approved information "
        "used by Nexora AI."
    )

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
        st.session_state.company_context = new_context.strip()

        st.success("Company settings updated for this session.")
        st.rerun()
        
