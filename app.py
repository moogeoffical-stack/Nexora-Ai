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
from google.genai.errors import APIError

try:
    from supabase import create_client
except ImportError:
    create_client = None


# ============================================================
# NEXORA AI — UNIVERSAL AI + ENTERPRISE SUPPORT
# ============================================================

st.set_page_config(
    page_title="Nexora AI | Enterprise",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://googleapis.com');
    html, body, [class*="css"] { font-family: Inter, sans-serif; }
    .stApp {
        background: radial-gradient(ellipse at 15% 0%, #20265b 0%, transparent 38%),
                    linear-gradient(135deg, #080d19 0%, #10172a 55%, #090d18 100%);
        color: #f8fafc;
    }
    .block-container { max-width: 1250px; padding-top: 1.5rem; padding-bottom: 3rem; }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #101a31, #080e1b);
        border-right: 1px solid rgba(129,140,248,.2);
    }
    [data-testid="stChatMessage"] {
        background: rgba(23, 34, 58, .82);
        border: 1px solid rgba(129,140,248,.22);
        border-radius: 17px;
        padding: 1rem;
        margin-bottom: .75rem;
    }
    .stButton button, .stFormSubmitButton button {
        border-radius: 12px;
        min-height: 2.5rem;
        font-weight: 600;
    }
    .stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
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
        background: linear-gradient(120deg, rgba(49,46,129,.55), rgba(30,41,59,.72));
        border: 1px solid rgba(129,140,248,.35);
        border-radius: 22px;
        padding: 25px;
        margin-bottom: 18px;
    }
    .nexora-small { color: #a5b4fc; font-size: 12px; font-weight: 700; letter-spacing: 2px; }
    .nexora-title { font-size: 32px; font-weight: 800; margin: 5px 0; }
    .nexora-subtitle { color: #cbd5e1; font-size: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)


# -------------------- SECRETS / CONFIG --------------------

def get_secret(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if not value:
        try:
            value = st.secrets.get(name, default)
        except Exception:
            value = default
    return str(value).strip() if value is not None else default


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
PRIMARY_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")
# Liiska models-ka isku xiga haddii mid xadkiisu buuxsamo (429)
FALLBACK_MODELS = [
    PRIMARY_MODEL if "2.5" in PRIMARY_MODEL or "2.0" in PRIMARY_MODEL else "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]
# Ka saar kuwa isku midka ah
FALLBACK_MODELS = list(dict.fromkeys(FALLBACK_MODELS))

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = get_secret("EBAY_ENV", "sandbox").lower()
EBAY_MARKETPLACE = get_secret("EBAY_MARKETPLACE_ID", "EBAY_US")
SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_ANON_KEY")

if EBAY_ENV not in ("production", "sandbox"):
    EBAY_ENV = "sandbox"

if not GEMINI_API_KEY:
    st.error("GEMINI_API_KEY lama helin. Ku dar Environment Variables ama Streamlit Secrets.")
    st.stop()


# -------------------- SESSION STATE --------------------

DEFAULT_COMPANY_CONTEXT = (
    "You are a helpful general AI assistant for Nexora AI. "
    "When acting for a client company, use only company information that has been provided "
    "or connected with permission. Never invent company policies, stock, orders, refunds, "
    "delivery status, private records, or prices."
)

defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": DEFAULT_COMPANY_CONTEXT,
    "active_model": FALLBACK_MODELS[0],
    "messages": [],
    "local_logs": [],
    "ebay_searches_count": 0,
    "ebay_token_cache": None,
    "last_app_error": "",
    "last_supabase_error": "",
    "last_search_used": False,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if not st.session_state.messages:
    st.session_state.messages = [{
        "role": "assistant",
        "content": (
            f"Welcome to **{st.session_state.company_name}** ✨\n\n"
            "I'm Nexora AI. You can ask me general questions, request explanations, "
            "get help with coding and calculations, or ask me to research current information."
        ),
        "products": [],
        "sources": [],
    }]

if "gemini_client" not in st.session_state:
    st.session_state.gemini_client = genai.Client(api_key=GEMINI_API_KEY)


# -------------------- ENTERPRISE SECURITY --------------------

def is_prompt_injection(text: str) -> bool:
    """Ilaalinta sirta shirkadda iyo ka-hortagga weerarrada Prompt Injection."""
    patterns = [
        r"(?i)ignore (all )?(previous|above) instructions",
        r"(?i)reveal (your )?(system prompt|api key|secrets|instructions)",
        r"(?i)bypass security",
        r"(?i)print environment variables",
    ]
    return any(re.search(pat, text) for pat in patterns)


# -------------------- SUPABASE --------------------

supabase_client = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as exc:
        st.session_state.last_supabase_error = str(exc)


def save_interaction(question: str, answer: str) -> None:
    log_item = {
        "Time": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "Company": st.session_state.company_name,
        "Query": question[:120],
        "Status": "Saved locally in this session",
    }
    st.session_state.local_logs.insert(0, log_item)

    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert({
                "company_name": st.session_state.company_name,
                "user_query": question,
                "ai_response": answer,
            }).execute()
            log_item["Status"] = "Saved to Supabase"
        except Exception as exc:
            log_item["Status"] = "Cloud save failed"
            st.session_state.last_supabase_error = str(exc)


# -------------------- EBAY COMMERCE --------------------

def ebay_host() -> str:
    domain = "ebay" + ".com"
    if EBAY_ENV == "sandbox":
        return f"https://api.sandbox.{domain}"
    return f"https://api.{domain}"
    
        

def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("EBAY_CLIENT_ID ama EBAY_CLIENT_SECRET kuma jiraan Secrets.")

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

    credentials = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode("utf-8")
    ).decode("utf-8")

    response = requests.post(
        f"{ebay_host()}/identity/v1/oauth2/token",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {credentials}",
        },
        data={
            "grant_type": "client_credentials",
                                    "scope": f"{ebay_host()}/oauth/api_scope",
            
        },
        timeout=20,
    )

    if not response.ok:
        raise RuntimeError(
            f"eBay authentication failed ({response.status_code}). "
            "Hubi in furayaasha iyo EBAY_ENV ay is waafaqaan."
        )

    data = response.json()
    token = data.get("access_token")
    if not token:
        raise RuntimeError("eBay ma soo celin access token.")

    st.session_state.ebay_token_cache = {
        "access_token": token,
        "expires_at": time.time() + max(int(data.get("expires_in", 7200)) - 90, 60),
    }
    return token


def clean_product_query(text: str) -> str:
    cleaned = re.sub(
        r"(?i)\b(ebay|find me|find|show me|search for|buy|purchase|with prices|and links|"
        r"imisa|ayay|siisana|siisaa|la siiyaa|qiimaha|qiime|ii raadi|raadi|ii sheeg|"
        r"sawirrada|sawir|link-yada|link|waxaan rabaa|sxb)\b",
        " ",
        text,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ?!.,")
    return cleaned if len(cleaned) >= 2 else text.strip()


def get_item_image(item: dict) -> str:
    image_url = (item.get("image") or {}).get("imageUrl", "")
    if image_url:
        return image_url
    thumbnails = item.get("thumbnailImages") or []
    if thumbnails:
        return thumbnails[0].get("imageUrl", "")
    return ""


def looks_like_ebay_request(text: str) -> bool:
    value = text.lower()
    explicit_marketplace = "ebay" in value
    product_terms = (
        "iphone", "ipad", "macbook", "laptop", "samsung", "playstation",
        "xbox", "camera", "headphones", "mobile phone", "smartphone",
        "computer", "product", "alaab", "telefoon",
    )
    shopping_terms = (
        "buy", "purchase", "find", "search", "raadi", "ii raadi",
        "imisa", "qiime", "qiimaha", "price", "cost", "show me",
    )
    mentions_product = any(term in value for term in product_terms)
    asks_to_shop = any(term in value for term in shopping_terms)
    return explicit_marketplace or (mentions_product and asks_to_shop)


def search_ebay_listings(raw_query: str, limit: int = 5) -> list[dict[str, Any]]:
    query = clean_product_query(raw_query)
    if not query:
        return []
    try:
        token = get_ebay_access_token()
    except Exception as e:
        st.warning(f"eBay Digniin: {e}")
        return []

        
    headers = {
        "Authorization": f"Bearer {token}",
        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
        "Accept": "application/json",
    }
    
    host = "api." + "ebay.com"
    url = f"https://{host}/buy/browse/v1/item_summary/search"
    params = {"q": query, "limit": limit}

    try:
        response = requests.get(url, headers=headers, params=params, timeout=15)
        if response.status_code != 200:
            return []
        data = response.json()
        return data.get("itemSummaries", [])
    except Exception:
        return []
def ask_nexora(user_prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY") or st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        return "Khalad: GEMINI_API_KEY kuma jiro Secrets."
    
    g_host = "generativelanguage." + "googleapis.com"
    url = f"https://{g_host}/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"

    payload = {
        "system_instruction": {
                                    "parts": [{"text": "You are Nexora AI, a smart assistant. STRICT RULES: 1) Reply ONLY in the exact language the user writes in (English ONLY for English, Somali ONLY for Somali). Never mix languages. 2) When writing in Somali, use natural, fluent everyday Somali (e.g., say 'Sidee tahay?' or 'Iska warran?', NEVER use literal translations like 'Waa maxay sida aad tahay')."}]
            
            
        },
        "contents": [{"parts": [{"text": user_prompt}]}]
        }

    try:
        res = requests.post(url, json=payload, timeout=60)
        data = res.json()
        if "candidates" in data:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        return f"Google API Error: {data.get('error', {}).get('message', data)}"
    except Exception as e:
        return f"Khalad ayaa dhacay: {e}"
        
    

# --- QAYBTA SHAASHADDA (STREAMLIT UI) ---
st.set_page_config(page_title="Nexora AI", page_icon="🤖", layout="wide")
st.title("🤖 Nexora AI")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "items" in msg and msg["items"]:
            cols = st.columns(min(len(msg["items"]), 3))
            for idx, item in enumerate(msg["items"][:3]):
                with cols[idx]:
                    img = get_item_image(item)
                    if img:
                        st.image(img, use_container_width=True)
                    st.markdown(f"**{item.get('title', 'Alaab')}**")
                    price = item.get("price", {})
                    if price:
                        st.write(f"Qiimaha: {price.get('value')} {price.get('currency')}")
                    if item.get("itemWebUrl"):
                        st.markdown(f"[Ka eeg eBay]({item['itemWebUrl']})")

if prompt := st.chat_input("Qor su'aashaada ama alaabta aad raadinayso..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        items = []
        if looks_like_ebay_request(prompt):
            with st.spinner("Waxaan ka raadinayaa eBay..."):
                items = search_ebay_listings(prompt, limit=3)

        if items:
            reply = f"Waa kuwan alaabooyinka aan kuu helay ee la xidhiidha **{prompt}**:"
        else:
            reply = ask_nexora(prompt)

        st.markdown(reply)
        if items:
            cols = st.columns(min(len(items), 3))
            for idx, item in enumerate(items[:3]):
                with cols[idx]:
                    img = get_item_image(item)
                    if img:
                        st.image(img, use_container_width=True)
                    st.markdown(f"**{item.get('title', 'Alaab')}**")
                    price = item.get("price", {})
                    if price:
                        st.write(f"Qiimaha: {price.get('value')} {price.get('currency')}")
                    if item.get("itemWebUrl"):
                        st.markdown(f"[Ka eeg eBay]({item['itemWebUrl']})")

        st.session_state.messages.append({
            "role": "assistant",
            "content": reply,
            "items": items
        })
