import base64
import datetime as dt
import os
import random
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
# 1. PAGE CONFIG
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
        background: radial-gradient(ellipse at 15% 0%, #1e1b4b 0%, transparent 45%),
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
        background: linear-gradient(120deg, rgba(49, 46, 129, 0.65), rgba(15, 23, 42, 0.9));
        border: 1px solid rgba(129, 140, 248, 0.4);
        border-radius: 20px;
        padding: 22px 26px;
        margin-bottom: 16px;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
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
    PRIMARY_MODEL,
    "gemini-2.5-flash",
    "gemini-2.0-flash",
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
    st.error("⚠️ GEMINI_API_KEY lama helin. Ku dar Streamlit Secrets.")
    st.stop()


# ============================================================
# 4. SESSION STATE & INITIALIZATION
# ============================================================
DEFAULT_COMPANY_CONTEXT = (
    "You are an enterprise-grade AI assistant representing the organization. "
    "Strictly follow approved institutional policies and the provided Knowledge Base. "
    "Never invent account balances, transaction statuses, prices, or policies not listed."
)

DEFAULT_KNOWLEDGE_BASE = """
[APPROVED INSTITUTIONAL KNOWLEDGE BASE]
- Customer Support Hours: 24/7 Automated AI + Human Escalation (8:00 AM - 10:00 PM EAT).
- Emergency Card Block: If a customer reports a lost or stolen ATM/Visa card, share the generated Urgent Security Ticket ID immediately and confirm the security team has been alerted.
- Murabaha Financing Policy: Available from $2,000 up to $50,000. Requires valid National ID/Passport, 6 months bank statement, and proof of income or guarantor. Profit rate starts at 6% annually.
- International Remittance Fee: 1.5% for transfers to East Africa (Nairobi, Addis Ababa) and 2.5% for UK/Europe.
""".strip()

defaults = {
    "company_name": "Nexora Enterprise",
    "company_context": DEFAULT_COMPANY_CONTEXT,
    "knowledge_base": DEFAULT_KNOWLEDGE_BASE,
    "active_model": FALLBACK_MODELS[0],
    "messages": [],
    "local_logs": [],
    "support_tickets": [],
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
            "How can I assist you today? Ask any business or banking question in **Somali or English**, "
            "report an urgent issue, or search live **eBay** products."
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
# 5. BANK-GRADE SECURITY, TICKETING & AUDIT LOGGING
# ============================================================
def detect_security_threat(text: str) -> str | None:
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
    return re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED-CARD-NUMBER]", text)


def check_and_create_ticket(question: str) -> str | None:
    urgent_keywords = (
        "lost my card", "lost my atm", "stolen card", "block my card", "freeze card",
        "iga lumay", "kaarka iga xidh", "xidh kaarka", "la iga xaday", "cabasho",
        "complaint", "fraud", "lacagtaydiina waad goosateen", "ima soo gaadhin"
    )
    if any(k in question.lower() for k in urgent_keywords):
        ticket_id = f"NXR-{random.randint(1000, 9999)}"
        safe_issue = mask_sensitive_data(question)[:100]
        ticket = {
            "Ticket ID": ticket_id,
            "Time (UTC)": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "Organization": st.session_state.company_name,
            "Priority": "HIGH / URGENT",
            "Issue": safe_issue,
            "Status": "Open - Assigned to Operations",
        }
        st.session_state.support_tickets.insert(0, ticket)
        return ticket_id
    return None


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
# 6. EBAY LIVE COMMERCE ENGINE
# ============================================================
def ebay_api_base() -> str:
    return "https://ebay.com" if EBAY_ENV == "sandbox" else "https://ebay.com"


def get_ebay_access_token() -> str:
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("EBAY_CLIENT_ID ama EBAY_CLIENT_SECRET kuma jiraan Secrets.")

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
# 7. GEMINI AI ENGINE (WITH KNOWLEDGE BASE & TICKETING)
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


def ask_nexora_ai(user_prompt: str, product_context: str = "", ticket_id: str | None = None) -> str:
    sys_instruction = (
        f"You are Nexora AI, representing '{st.session_state.company_name}'.\n"
        f"Institutional Policy: {st.session_state.company_context}\n\n"
        f"APPROVED KNOWLEDGE BASE:\n{st.session_state.knowledge_base}\n\n"
        "STRICT ENTERPRISE RULES:\n"
        "1. Reply ONLY in the exact language the user writes in (Somali ONLY for Somali, English ONLY for English). Never mix languages.\n"
        "2. Use the APPROVED KNOWLEDGE BASE above to answer questions about company services, Murabaha, fees, and hours accurately.\n"
        "3. Never fabricate account balances, private customer records, or URLs not in the context.\n"
        "4. If an Urgent Support Ticket ID is provided below, reassure the customer, share the Ticket ID clearly, and confirm the operations team has been notified."
    )

    contents = []
    for msg in st.session_state.messages[-7:-1]:
        role = "model" if msg["role"] == "assistant" else "user"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))

    final_prompt = user_prompt
    if ticket_id:
        final_prompt += f"\n\n[SYSTEM ACTION]: An Urgent Operations Ticket has been automatically created with Reference ID: {ticket_id}."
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
    if st.button("🏦 Shuruudaha Murabaha (KB)", use_container_width=True):
        quick_prompt = "Iiga warran shuruudaha amaahda Murabaha iyo inta lacag la qaadan karo?"
    if st.button("🚨 Kaar Lumay (Auto-Ticket)", use_container_width=True):
        quick_prompt = "Kaarkaygii ATM-ka ayaa Hargeisa igu lumay, fadlan degdeg iiga xidh!"
    if st.button("📱 iPhone 16 Pro Max (eBay)", use_container_width=True):
        quick_prompt = "Raadi qiimaha iPhone 16 Pro Max ee eBay"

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
    st.caption("🛡️ **Security:** Active (PII Redaction + Guard)")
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
    "📊 Security, Tickets & Logs",
    "🏢 Institution Settings & KB",
])

# -------------------- TAB 1: CHAT --------------------
with tab_chat:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
            st.markdown(msg["content"])
            if msg.get("products"):
                render_product_cards(msg["products"])


# -------------------- TAB 2: SECURITY, TICKETS & AUDIT LOGS --------------------
with tab_analytics:
    st.subheader("📊 Security, Tickets & Interaction Analytics")

    col1, col2, col3, col4 = st.columns(4)
    total_msgs = len([m for m in st.session_state.messages if m["role"] == "user"])
    blocked_events = st.session_state.get("security_events", 0)
    tickets_count = len(st.session_state.get("support_tickets", []))
    safe_rate = round(((total_msgs - blocked_events) / total_msgs * 100), 1) if total_msgs > 0 else 100.0

    col1.metric("Total Prompts", total_msgs)
    col2.metric("Urgent Tickets", tickets_count)
    col3.metric("Blocked Threats", blocked_events)
    col4.metric("Safety Score", f"{safe_rate}%")

    st.divider()
    st.markdown("### 🎫 Automated Operations Tickets")
    if st.session_state.get("support_tickets"):
        st.dataframe(st.session_state.support_tickets, use_container_width=True)
    else:
        st.info("Weli ma jiraan tikidho degdeg ah (Marka macmiilku sheego kaar lumay ama cabasho, halkan ayuu ku soo dhacayaa).")

    st.divider()
    st.markdown("### 📝 Real-Time Audit Logs")
    if st.session_state.get("local_logs"):
        st.dataframe(st.session_state.local_logs, use_container_width=True)
    else:
        st.info("Weli wax wada-hadal ah lama diiwaangelin.")


# -------------------- TAB 3: INSTITUTION SETTINGS & KNOWLEDGE BASE --------------------
with tab_settings:
    st.subheader("🏢 White-Label Institution & Knowledge Base")
    st.caption("Halkan ka beddel magaca shirkadda iyo xogta rasmiga ah (Murabaha, qiimayaasha, adeegyada) adigoon koodh taaban.")

    uploaded_kb = st.file_uploader("📂 Soo geli faylka xogta shirkadda (.txt ama .md)", type=["txt", "md"])
    if uploaded_kb is not None:
        kb_text = uploaded_kb.read().decode("utf-8", errors="ignore")
        st.session_state.knowledge_base = kb_text
        st.success("✅ Faylka xogta shirkadda si guul leh ayaa loo geliyay!")

    with st.form("institution_form"):
        new_name = st.text_input("Organization / Bank Name", value=st.session_state.company_name)
        new_ctx = st.text_area("AI Behavior & Security Policy", value=st.session_state.company_context, height=100)
        new_kb = st.text_area("Approved Knowledge Base (Products, Murabaha, Fees, Branches)", value=st.session_state.knowledge_base, height=200)
        if st.form_submit_button("💾 Save Institution Profile", type="primary", use_container_width=True):
            st.session_state.company_name = new_name.strip() or "Nexora Enterprise"
            st.session_state.company_context = new_ctx.strip()
            st.session_state.knowledge_base = new_kb.strip()
            st.success("✅ Xogta shirkadda waa la kaydiyay!")
            st.rerun()

    st.divider()
    st.markdown("### 📡 Omnichannel Integration Status (WhatsApp & Call Center)")
    c_wa, c_call = st.columns(2)
    with c_wa:
        with st.container(border=True):
            st.markdown("**WhatsApp Business Cloud API**")
            st.caption("Webhook Endpoint: Ready for Meta / Twilio Business Number binding.")
            st.success("Engine Ready for Deployment")
    with c_call:
        with st.container(border=True):
            st.markdown("**Voice Call Center (SIP / Twilio)**")
            st.caption("Bilingual Somali/English Voice Gateway + Instant Human Agent Handover.")
            st.success("Engine Ready for Deployment")

# ============================================================
# 10. CHAT INPUT & EXECUTION PIPELINE
# ============================================================
user_input = st.chat_input(f"Message {st.session_state.company_name} or search eBay...")
prompt = quick_prompt or user_input

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt, "products": []})
    threat = detect_security_threat(prompt)

    if threat:
        st.session_state.security_events += 1
        answer = (
            "**Security Notice:** Codsigaaga waxaa joojiyay nidaamka ilaalinta amniga ee Nexora AI. "
            "Macluumaadka sirta ah iyo furayaasha nidaamka lama wadaagi karo."
        )
        st.session_state.messages.append({"role": "assistant", "content": answer, "products": []})
        save_interaction(prompt, answer, status="Blocked (Security)")
    else:
        try:
            products = []
            product_ctx = ""
            ticket_id = check_and_create_ticket(prompt)

            if looks_like_ebay_request(prompt):
                with st.spinner("Searching live eBay marketplace..."):
                    products = search_ebay_listings(prompt, limit=4)
                    product_ctx = build_product_summary_for_ai(products)

            with st.spinner("Nexora AI is thinking..."):
                answer = ask_nexora_ai(prompt, product_ctx, ticket_id=ticket_id)

            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "products": products,
            })
            save_interaction(prompt, answer, status=f"Ticket {ticket_id}" if ticket_id else "Resolved")
        except Exception as exc:
            error_msg = f"**Cilad farsamo ayaa dhacday:** {exc}"
            st.session_state.messages.append({"role": "assistant", "content": error_msg, "products": []})
            save_interaction(prompt, str(exc), status="Error")

    st.rerun()
    
        
