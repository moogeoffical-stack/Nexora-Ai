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

st.set_page_config(
    page_title="Nexora AI | Enterprise",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://googleapis.com');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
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
    margin-bottom: 0.75rem;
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
""", unsafe_allow_html=True)

def get_secret(name: str, default: str = "") -> str:
    try:
        val = st.secrets.get(name, default)
    except Exception:
        val = os.getenv(name, default)
    return str(val).strip() if val is not None else default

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

defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": "You are a professional customer support assistant. Use only provided company info. Never invent prices or policies.",
    "messages": [],
    "local_logs": [],
    "ebay_searches_count": 0,
    "ebay_token_cache": None,
    "last_app_error": "",
    "last_supabase_error": "",
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not st.session_state.messages:
    st.session_state.messages = [{
        "role": "assistant",
        "content": f"Welcome to **{st.session_state.company_name}** ✨\n\nI'm Nexora AI. How can I help you today?",
        "products": [],
    }]

if "gemini_client" not in st.session_state:
    st.session_state.gemini_client = genai.Client(api_key=GEMINI_API_KEY)

supabase_client = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception:
        supabase_client = None

def save_interaction(question: str, answer: str) -> None:
    log_item = {
        "Time": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "Company": st.session_state.company_name,
        "Query": question[:120],
        "Status": "Saved locally",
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

def ebay_host() -> str:
    return "https://ebay.com" if EBAY_ENV == "sandbox" else "https://ebay.com"

def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("eBay credentials missing in Secrets.")
    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]
    creds = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    res = requests.post(
        f"{ebay_host()}/identity/v1/oauth2/token",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {creds}"},
        data={"grant_type": "client_credentials", "scope": "https://ebay.com"},
        timeout=15,
    )
    if not res.ok:
        raise RuntimeError(f"eBay auth failed: {res.status_code}")
    data = res.json()
    token = data.get("access_token")
    st.session_state.ebay_token_cache = {
        "access_token": token,
        "expires_at": time.time() + max(int(data.get("expires_in", 7200)) - 90, 60),
    }
    return token

def clean_product_query(text: str) -> str:
    cleaned = re.sub(
        r"(?i)\b(ebay|find me|find|show me|search for|buy|purchase|with prices|and links|"
        r"imisa|ayay|siisana|siisaa|la siiyaa|qiimaha|qiime|ii raadi|raadi|ii sheeg|"
        r"waxaan rabaa|ama|iyo|sxb|mahadsanid|ka|ku|ee)\b",
        " ",
        text,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ?!.,")
    return cleaned if len(cleaned) >= 2 else text.strip()

def search_ebay_listings(raw_query: str, limit: int = 5) -> list[dict[str, Any]]:
    clean_q = clean_product_query(raw_query)
    if not clean_q:
        return []
    token = get_ebay_access_token()
    res = requests.get(
        f"{ebay_host()}/buy/browse/v1/item_summary/search",
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACE,
            "Accept": "application/json",
        },
        params={"q": clean_q[:100], "limit": min(max(int(limit), 1), 10)},
        timeout=15,
    )
    if not res.ok:
        raise RuntimeError(f"eBay search failed: {res.status_code}")
    items = res.json().get("itemSummaries") or []
    results = []
    for item in items:
        price = item.get("price") or {}
        img = (item.get("image") or {}).get("imageUrl", "")
        results.append({
            "title": item.get("title") or "Untitled listing",
            "price": price.get("value"),
            "currency": price.get("currency") or "",
            "condition": item.get("condition") or "Not specified",
            "url": item.get("itemWebUrl") or "",
            "image": img,
        })
    st.session_state.ebay_searches_count += 1
    return results

def looks_like_product_search(text: str) -> bool:
    keywords = [
        "ebay", "find", "show me", "search", "product", "buy", "price",
        "iphone", "ipad", "macbook", "laptop", "samsung", "playstation",
        "xbox", "camera", "headphones", "telefoon", "mobile", "computer",
        "alaab", "qiime", "qiimaha", "raadi", "imisa", "siisana", "siiyaa"
    ]
    return any(w in text.lower() for w in keywords)

def make_product_context(products: list[dict]) -> str:
    if not products:
        return "No matching eBay listings were returned."
    return "\n".join(
        f"{i}. {p['title']} | {p['price']} {p['currency']} | {p['url']}"
        for i, p in enumerate(products, 1)
    )

def ask_gemini(question: str, product_context: str = "") -> str:
    sys_inst = (
        f"You are Nexora AI, customer support for {st.session_state.company_name}.\n"
        f"Context: {st.session_state.company_context}\n"
        "Reply in the exact language used by the customer (Somali or English). "
        "Keep answers concise, friendly, and accurate."
    )
    history = []
    for m in st.session_state.messages[-7:-1]:
        role = "model" if m["role"] == "assistant" else "user"
        history.append(types.Content(role=role, parts=[types.Part.from_text(text=m["content"])]))

    prompt_txt = question.strip()
    if product_context:
        prompt_txt += "\n\nVerified eBay results:\n" + product_context
    history.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt_txt)]))

    for attempt in range(2):
        try:
            res = st.session_state.gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=history,
                config=types.GenerateContentConfig(system_instruction=sys_inst, temperature=0.3, max_output_tokens=600),
            )
            if res.text and res.text.strip():
                return res.text.strip()
        except Exception as exc:
            if attempt == 0 and ("429" in str(exc) or "quota" in str(exc).lower()):
                time.sleep(2)
                continue
            raise exc
    raise RuntimeError("Empty response from Gemini.")

def render_products(products: list[dict]) -> None:
    if not products:
        return
    st.markdown("#### 🛍️ eBay Product Results")
    for p in products:
        with st.container(border=True):
