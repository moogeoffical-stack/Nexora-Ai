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
# 1. PAGE CONFIG (MAR KALIYA AYAA LA WACAA)
# ============================================================
st.set_page_config(
    page_title="Nexora AI | Enterprise Platform",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# 2. ENTERPRISE UI STYLING
# ============================================================
st.markdown(
    """
    <style>
    @import url('https://googleapis.com');
    #MainMenu, footer {visibility: hidden;}
    header {background: transparent !important;}
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .stApp {
        background: radial-gradient(ellipse at 15% 0%, #1e1b4b 0%, transparent 40%),
                    linear-gradient(135deg, #060913 0%, #0f172a 55%, #070b14 100%);
        color: #f8fafc;
    }
    .block-container { max-width: 1220px; padding-top: 1.4rem; padding-bottom: 3rem; }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a, #060a14);
        border-right: 1px solid rgba(99, 102, 241, 0.25);
    }
    [data-testid="stChatMessage"] {
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(129, 140, 248, 0.25);
        border-radius: 16px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.75rem;
    }
    .stButton button, .stFormSubmitButton button {
        border-radius: 12px;
        min-height: 2.5rem;
        font-weight: 600;
    }
    .stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
        background: linear-gradient(90deg, #4f46e5, #7c3aed);
        border: 0;
    }
    [data-testid="stMetric"] {
        background: rgba(30, 41, 59, 0.75);
        border: 1px solid rgba(129, 140, 248, 0.22);
        border-radius: 14px;
        padding: 14px;
    }
    .nexora-hero {
        background: linear-gradient(120deg, rgba(49, 46, 129, 0.6), rgba(15, 23, 42, 0.85));
        border: 1px solid rgba(129, 140, 248, 0.35);
        border-radius: 20px;
        padding: 22px 26px;
        margin-bottom: 16px;
    }
    .nexora-badge {
        display: inline-block;
        background: rgba(16, 185, 129, 0.15);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.4);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
        margin-bottom: 8px;
    }
    .nexora-title { font-size: 30px; font-weight: 800; margin: 2px 0; color: #ffffff; }
    .nexora-subtitle { color: #cbd5e1; font-size: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 3. CONFIGURATION & SECRETS
# ============================================================
def get_secret(name: str, default: str = "") -> str:
    value = None
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    if not value:
        value = os.getenv(name, default)
    return str(value).replace("\n", "").replace("\r", "").strip() if value is not None else default


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
PRIMARY_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")
FALLBACK_MODELS = list(dict.fromkeys([
    PRIMARY_MODEL if PRIMARY_MODEL.startswith("gemini-2.") else "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]))

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = get_secret("EBAY_ENV", "production").lower()
EBAY_MARKETPLACE = get_secret("EBAY_MARKETPLACE_ID", "EBAY_US")

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_ANON_KEY") or get_secret("SUPABASE_KEY")

if EBAY_ENV not in ("production", "sandbox"):
    EBAY_ENV = "production"

if not GEMINI_API_KEY:
    st.error("⚠️ GEMINI_API_KEY lama helin. Ku dar Render Environment Variables ama Streamlit Secrets.")
    st.stop()


# ============================================================
# 4. SESSION STATE & INITIALIZATION
# ============================================================
DEFAULT_COMPANY_CONTEXT = (
    "You are an enterprise-grade AI assistant representing the organization. "
    "Strictly follow approved institutional policies. Never invent account balances, "
    "transaction statuses, refunds, prices, stock, or internal records. If live backend "
    "verification is required, direct the user to the official verified support channel."
)

defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": DEFAULT_COMPANY_CONTEXT,
    "active_model": FALLBACK_MODELS[0],
    "messages": [],
    "local_logs": [],
    "security_events": 0,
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
            f"Welcome to **{st.session_state.company_name}** powered by **Nexora AI** ✨\n\n"
            "How can I assist you today? Ask any business question in **Somali or English**, "
            "or search live **eBay** products."
        ),
        "products": [],
    }]

if "gemini_client" not in st.session_state:
    st.session_state.gemini_client = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(timeout=25000),
    )

supabase_client = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as exc:
        st.session_state.last_supabase_error = str(exc)


# ============================================================
# 5. BANK-GRADE SECURITY & AUDIT LOGGING
# ============================================================
def detect_security_threat(text: str) -> str | None:
    """Ka-hortagga Prompt Injection iyo dalabaadka sirta nidaamka."""
    injection_patterns = [
        r"(?i)ignore\s+(all\s+)?(previous|above|prior)\s+instructions",
        r"(?i)reveal\s+(your\s+)?(system\s+prompt|api\s*key|secrets|env|instructions)",
        r"(?i)bypass\s+(security|rules|policy)",
        r"(?i)print\s+(os\.environ|environment|secrets)",
        r"(?i)act\s+as\s+(root|admin|developer\s+mode)",
    ]
    for pat in injection_patterns:
        if re.search(pat, text):
            return "PROMPT_INJECTION_BLOCKED"
    return None


def mask_sensitive_data(text: str) -> str:
    """Qarinta lambarrada kaararka bangiga (PCI-DSS) ka hor intaan la kaydin logs-ka."""
    return re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED-CARD-NUMBER]", text)


def save_interaction(question: str, answer: str, status: str = "Resolved") -> None:
    safe_q = mask_sensitive_data(question)
    safe_a = mask_sensitive_data(answer)
    log_item = {
        "Time (UTC)": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "Organization": st.session_state.company_name,
        "Query": safe_q[:120],
        "Status": status,
    }
    st.session_state.local_logs.insert(0, log_item)

    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert({
                "company_name": st.session_state.company_name,
                "user_query": safe_q,
                "ai_response": safe_a,
            }).execute()
            log_item["Status"] = f"{status} (Cloud)"
        except Exception as exc:
            st.session_state.last_supabase_error = str(exc)


# ============================================================
# 6. EBAY LIVE COMMERCE ENGINE (UNIFIED SANDBOX / PRODUCTION)
# ============================================================
def ebay_api_base() -> str:
    return "https://ebay.com" if EBAY_ENV == "sandbox" else "https://ebay.com"


def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("EBAY_CLIENT_ID ama EBAY_CLIENT_SECRET kuma jiraan Secrets.")

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

    base_url = ebay_api_base()
    credentials = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode("utf-8")
    ).decode("ascii")

    response = requests.post(
        f"{base_url}/identity/v1/oauth2/token",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {credentials}",
        },
        data={
            "grant_type": "client_credentials",
            # eBay waxay mar walba u baahan tahay production scope xitaa sandbox-ka
            "scope": "https://ebay.com",
        },
        timeout=15,
    )

    if not response.ok:
        raise RuntimeError(
            f"eBay Auth Error ({response.status_code}): Hubi in EBAY_ENV ({EBAY_ENV}) iyo furayaashaada ay is leeyihiin."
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
        r"sawirrada|sawir|link-yada|link|waxaan rabaa|sxb|mahadsanid|ka|ku|ee)\b",
        " ",
        text,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ?!.,")
    return cleaned if len(cleaned) >= 2 else text.strip()


def extract_item_image(item: dict) -> str:
    img = (item.get("image") or {}).get("imageUrl", "")
    if img:
        return img
    for thumb in item.get("thumbnailImages") or []:
        if thumb.get("imageUrl"):
            return thumb["imageUrl"]
    for extra in item.get("additionalImages") or []:
        if extra.get("imageUrl"):
            return extra["imageUrl"]
    return ""


def looks_like_ebay_request(text: str) -> bool:
    val = text.lower()
    if "ebay" in val:
        return True
    products = (
        "iphone", "ipad", "macbook", "laptop", "samsung", "playstation",
        "xbox", "camera", "headphones", "smartphone", "computer", "watch",
        "alaab", "telefoon",
    )
    actions = (
        "buy", "purchase", "find", "search", "raadi", "ii raadi",
        "imisa", "qiime", "qiimaha", "price", "cost", "show me", "deals",
    )
    return any(p in val for p in products) and any(a in val for a in actions)


def search_ebay_listings(raw_query: str, limit: int = 4) -> list[dict[str, Any]]:
    query = clean_product_query(raw_query)
    if not query:
        return []

    token = get_ebay_access_token()
    base_url = ebay_api_base()

    response = requests.get(
        f"{base_url}/buy/browse/v1/item_summary/search",
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACE,
            "Accept": "application/json",
        },
        params={"q": query[:100], "limit": min(max(int(limit), 1), 10)},
        timeout=15,
    )

    if not response.ok:
        raise RuntimeError(f"eBay Search Error ({response.status_code}): {response.text[:250]}")

    st.session_state.ebay_searches_count += 1
    items = response.json().get("itemSummaries") or []
    normalized = []

    for item in items:
        price = item.get("price") or {}
        normalized.append({
            "title": item.get("title") or "Untitled listing",
            "price": price.get("value"),
            "currency": price.get("currency") or "USD",
            "condition": item.get("condition") or "Not specified",
            "url": item.get("itemWebUrl") or "",
            "image": extract_item_image(item),
        })
    return normalized


# ============================================================
# 7. GEMINI AI ENGINE (WITH HISTORY & AUTOMATIC FALLBACK)
# ============================================================
def build_product_summary_for_ai(products: list[dict]) -> str:
    if not products:
        return "No matching listings returned from eBay."
    lines = []
    for idx, p in enumerate(products, 1):
        lines.append(
            f"{idx}. {p['title']} | Price: {p['price']} {p['currency']} | "
            f"Condition: {p['condition']} | Link: {p['url'] or 'None'}"
        )
    return "\n".join(lines)


def ask_nexora_ai(user_prompt: str, product_context: str = "") -> str:
    sys_instruction = (
        f"You are Nexora AI, representing '{st.session_state.company_name}'.\n"
        f"Institutional Policy & Context: {st.session_state.company_context}\n\n"
        "STRICT ENTERPRISE RULES:\n"
        "1. Reply ONLY in the exact language the user writes in (Somali ONLY for Somali, English ONLY for English). Never mix languages.\n"
        "2. When writing in Somali, use natural, fluent, polite Somali (e.g., 'Sidee tahay?' or 'Iska warran?').\n"
        "3. Never fabricate account balances, order statuses, banking policies, prices, or URLs.\n"
        "4. If verified eBay product results are provided below, summarize them clearly and accurately."
    )

    # Ku dar 6-dii fariimood ee u dambeysay si AI-gu u xasuusto wada-hadalka
    contents = []
    for msg in st.session_state.messages[-7:-1]:
        role = "model" if msg["role"] == "assistant" else "user"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))

    final_prompt = user_prompt
    if product_context:
        final_prompt += f"\n\nVerified eBay API Results:\n{product_context}"

    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=final_prompt)]))

    last_error = None
    for model_name in FALLBACK_MODELS:
        try:
            response = st.session_state.gemini_client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=sys_instruction,
                    temperature=0.25,
                    max_output_tokens=800,
                ),
            )
            st.session_state.active_model = model_name
            if response.text and response.text.strip():
                return response.text.strip()
        except APIError as err:
            last_error = err
            if err.code in (404, 429, 500, 503, 504):
                continue
            raise RuntimeError(f"Gemini API Error ({err.code}): {err.message}")
        except Exception as exc:
            last_error = exc
            continue

    raise RuntimeError(f"AI Models busy or unavailable. Details: {last_error}")


# ============================================================
# 8. UI COMPONENTS
# ============================================================
def render_product_cards(products: list[dict]) -> None:
    if not products:
        return
    st.markdown("#### 🛍️ Verified eBay Listings")
    cols = st.columns(min(len(products), 2))
    for idx, p in enumerate(products):
        with cols[idx % 2]:
            with st.container(border=True):
                c_img, c_info = st.columns([1, 2.2])
                with c_img:
                    if p.get("image"):
                        st.image(p["image"], use_container_width=True)
                    else:
                        st.caption("No image")
                with c_info:
                    st.markdown(f"**{p['title']}**")
                    if p.get("price") is not None:
                        st.write(f"**Price:** {p['price']} {p['currency']}")
                    st.caption(f"Condition: {p['condition']}")
                    if p.get("url", "").startswith("https://"):
                        st.markdown(f"[🔗 Open on eBay]({p['url']})")


# ============================================================
# 9. SIDEBAR & MAIN DASHBOARD
# ============================================================
quick_prompt = None
with st.sidebar:
    st.markdown("## ✨ Nexora AI")
    st.caption("ENTERPRISE & BANKING AI SUITE")
    st.divider()

    st.subheader("⚡ Quick Demos")
    if st.button("🏦 Banking & Enterprise Security", use_container_width=True):
        quick_prompt = "Sidee ayay Nexora AI u ilaalisaa xogta bangiyada iyo shirkadaha waaweyn?"
    if st.button("📱 iPhone 16 Pro Max (eBay)", use_container_width=True):
        quick_prompt = "Raadi qiimaha iPhone 16 Pro Max ee eBay"
    if st.button("💻 MacBook Pro M3 (eBay)", use_container_width=True):
        quick_prompt = "Find MacBook Pro M3 prices on eBay"

    st.divider()
    transcript = "\n\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in st.session_state.messages
    )
    st.download_button(
        "📥 Export Audit Transcript",
        data=transcript,
        file_name=f"nexora_audit_{dt.date.today()}.txt",
        mime="text/plain",
        use_container_width=True,
    )

    if st.button("🗑️ Reset Session", use_container_width=True):
        st.session_state.messages = [{
            "role": "assistant",
            "content": f"Welcome to **{st.session_state.company_name}** ✨\n\nHow can I assist you today?",
            "products": [],
        }]
        st.rerun()

    st.divider()
    st.caption(f"🏢 **Client:** {st.session_state.company_name}")
    st.caption(f"🛡️ **Security:** Active (PII Redaction + Guard)")
    st.caption(f"☁️ **Database:** {'Connected' if supabase_client else 'Session Memory'}")
    st.caption(f"🛍️ **eBay Mode:** {EBAY_ENV.upper()}")


st.markdown(
    f"""
    <div class="nexora-hero">
      <div class="nexora-badge">● ENTERPRISE GRADE • ZERO-TRUST READY</div>
      <div class="nexora-title">✨ {st.session_state.company_name}</div>
      <div class="nexora-subtitle">Autonomous Customer Support • Bilingual AI (Somali & English) • Live eBay Commerce</div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_chat, tab_analytics, tab_settings = st.tabs([
    "💬 AI Assistant & Commerce",
    "📊 Security & Audit Logs",
    "🏢 Institution Settings",
])


# -------------------- TAB 1: CHAT --------------------
with tab_chat:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
            st.markdown(msg["content"])
            if msg.get("products"):
                render_product_cards(msg["products"])

    user_input = st.chat_input(f"Message {st.session_state.company_name} or search eBay...")
    prompt = quick_prompt or user_input

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt, "products": []})
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="✨"):
            products = []
            threat = detect_security_threat(prompt)

            if threat:
                st.session_state.security_events += 1
                answer = (
                    "🛡️ **Security Notice:** Codsigaaga waxaa joojiyay nidaamka ilaalinta xogta ee Nexora AI. "
                    "Macluumaadka sirta ah iyo furayaasha nidaamka lama wadaagi karo."
                )
                st.warning(answer)
                save_interaction(prompt, answer, status="Blocked (Security)")
            else:
                try:
                    product_ctx = ""
                                  product_ctx = ""

                    # 1. Hubi haddii macaamiilku alaab (eBay / Commerce) raadinayo
                    commerce_keywords = ["buy", "price", "search", "ebay", "shop", "iib", "qiimo", "alaab"]
                    if any(word in prompt.lower() for word in commerce_keywords):
                        with st.spinner("Searching products..."):
                            products = search_ebay_products(prompt)  # Hubi magaca function-kaaga sare
                            if products:
                                product_ctx = f"\nAvailable products found: {products}"

                    # 2. Diyaari fariinta u socota AI-ga
                    with st.spinner("Nexora AI is thinking..."):
                        full_prompt = (
                            f"You are the AI assistant for {st.session_state.company_name}. "
                            f"Answer clearly and helpfully.\nUser query: {prompt}{product_ctx}"
                        )
                        answer = generate_ai_response(full_prompt)  # Ku beddel function-kaaga Gemini/OpenAI

                    # 3. Soo bandhig jawaabta iyo kaadhadhka alaabta
                    st.markdown(answer)
                    if products:
                        render_product_cards(products)

                    # 4. Ku kaydi taariikhda sheekada iyo diiwaanka (Audit Logs)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "products": products
                    })
                    save_interaction(prompt, answer, status="Success")

                except Exception as e:
                    error_msg = f"⚠️ **Cilad farsamo ayaa dhacday:** Fadlan mar kale isku day. (`{str(e)}`)"
                    st.error(error_msg)
                    save_interaction(prompt, str(e), status="Error")


# -------------------- TAB 2: SECURITY & AUDIT LOGS --------------------
with tab_analytics:
    st.subheader("📊 Security & Interaction Analytics")

    col1, col2, col3 = st.columns(3)
    total_msgs = len([m for m in st.session_state.messages if m["role"] == "user"])
    blocked_events = st.session_state.get("security_events", 0)
    safe_rate = round(((total_msgs - blocked_events) / total_msgs * 100), 1) if total_msgs > 0 else 100.0

    col1.metric("Total Prompts", total_msgs)
    col2.metric("Blocked Threats", blocked_events)
    col3.metric("Safety Score", f"{safe_rate}%")

    st.divider()
    st.markdown("### 📝 Recent Audit Logs")
    if "audit_logs" in st.session_state and st.session_state.audit_logs:
        st.dataframe(st.session_state.audit_logs, use_container_width=True)
    else:
        st.info("Weli ma jiraan wax diiwaan ah (No interactions recorded yet).")


# -------------------- TAB 3: INSTITUTION SETTINGS --------------------
with tab_settings:
    st.subheader("⚙️ Institution & AI Settings")

    new_name = st.text_input("Company / Institution Name", value=st.session_state.get("company_name", "Nexora AI"))
    strict_security = st.toggle("Enable Strict Security Shield", value=True)

    col_save, col_clear = st.columns(2)
    with col_save:
        if st.button("💾 Save Settings", use_container_width=True):
            st.session_state.company_name = new_name
            st.session_state.strict_security = strict_security
            st.success("Isbeddelka si guul ah ayaa loo kaydiyay!")

    with col_clear:
        if st.button("🗑️ Clear Chat History", use_container_width=True):
            st.session_state.messages = []
            st.rerun()
            
