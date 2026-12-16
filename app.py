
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
    

# ==========================================
# 11. GEMINI AI RESPONSE
# ==========================================

def ask_gemini(question, product_context=""):

    if not gemini_client:
        return (
            "Nexora AI is not connected to Gemini yet. "
            "Please check the GEMINI_API_KEY."
        )

    instruction = f"""
You are Nexora AI, a professional enterprise
customer support assistant.

Company: {st.session_state.company_name}

Company information:
{st.session_state.company_context}

Rules:
- Reply in the language used by the customer.
- Support Somali and English.
- Keep answers short and clear, usually 1-3 sentences.
- Be polite, professional and helpful.
- Never invent prices or product availability.
- Use the product information below when relevant.
- If product information is unavailable, say so honestly.

eBay product information:
{product_context}
"""

    history = []

    for message in st.session_state.messages[-12:]:

        role = (
            "user"
            if message["role"] == "user"
            else "model"
        )

        history.append(
            types.Content(
                role=role,
                parts=[
                    types.Part.from_text(
                        text=message["content"]
                    )
                ]
            )
        )

    try:

        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=history,
            config=types.GenerateContentConfig(
                system_instruction=instruction,
                temperature=0.4,
                max_output_tokens=500
            )
        )

        return response.text or (
            "Sorry, I could not generate a response."
        )

    except Exception as error:

        return (
            "Nexora AI is temporarily unable to respond. "
            "Please try again shortly."
        )


# ==========================================
# 12. PAGE DESIGN
# ==========================================

st.markdown("""
<style>

.stApp {
    background-color: #07111f;
    color: #ffffff;
}

h1, h2, h3, p, label {
    color: #ffffff;
}

[data-testid="stSidebar"] {
    background-color: #101d30;
}

.stButton button {
    border-radius: 10px;
    border: 1px solid #284768;
    background-color: #142943;
    color: white;
    width: 100%;
}

.stButton button:hover {
    border-color: #36b8ff;
    color: #36b8ff;
}

[data-testid="stChatMessage"] {
    background-color: #10233a;
    border-radius: 12px;
    padding: 12px;
}

[data-testid="stChatInput"] {
    border: 1px solid #284768;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 13. APP HEADER
# ==========================================

st.title("✨ Nexora AI")

st.caption(
    "ENTERPRISE SUPPORT & COMMERCE PLATFORM"
)

st.markdown(
    f"**🏢 Client:** {st.session_state.company_name}"
)

st.markdown("---")


# ==========================================
# 14. CONNECTION STATUS
# ==========================================

col1, col2, col3 = st.columns(3)

with col1:
    if gemini_client:
        st.success("Gemini: Connected")
    else:
        st.warning("Gemini: Not connected")

with col2:
    if supabase_client:
        st.success("Supabase: Connected")
    else:
        st.info("Supabase: Not configured")

with col3:
    if EBAY_CLIENT_ID and EBAY_CLIENT_SECRET:
        st.info(f"eBay: {EBAY_ENV}")
    else:
        st.warning("eBay: Not configured")


# ==========================================
# 15. MAIN TABS
# ==========================================

tab_chat, tab_analytics, tab_settings = st.tabs([
    "💬 AI Support",
    "📊 Analytics",
    "🏢 Company Settings"
])


# ==========================================
# 16. AI SUPPORT CHAT
# ==========================================

with tab_chat:

    st.subheader("💬 Talk to Nexora AI")

    st.caption(
        "Ask questions in Somali or English."
    )

    for message in st.session_state.messages:

        with st.chat_message(
            message["role"]
        ):

            st.markdown(
                message["content"]
            )

            for product in message.get(
                "products", []
            ):

                price = product.get("price", {})

                title = product.get(
                    "title", "Product"
                )

                image_url = product.get(
                    "image", {}
                ).get("imageUrl")

                link = product.get(
                    "itemWebUrl", ""
                )

                if image_url:
                    st.image(
                        image_url,
                        width=180
                    )

                st.markdown(f"**{title}**")

                if price:
                    st.write(
                        f"Price: {price.get('value', '')} "
                        f"{price.get('currency', '')}"
                    )

                if link:
                    st.link_button(
                        "View on eBay",
                        link
                    )

    user_input = st.chat_input(
        "Ask Nexora AI anything..."
    )

    prompt = (
        st.session_state.quick_prompt
        or user_input
    )

    if prompt:

        st.session_state.quick_prompt = ""

        st.session_state.messages.append({
            "role": "user",
            "content": prompt
        })

        products = []

        with st.spinner("Nexora AI is thinking..."):

            if looks_like_product_search(prompt):

                search_query = clean_search_query(
                    prompt
                )

                products = search_ebay_listings(
                    search_query
                )

            product_context = make_product_context(
                products
            )

            answer = ask_gemini(
                prompt,
                product_context
            )

        st.session_state.messages.append({
            "role": "assistant",
            "content": answer,
            "products": products
        })

        save_interaction(
            prompt,
            answer
        )

        st.rerun()
        
