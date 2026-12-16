import base64
import datetime
import os
import time
import requests
import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import APIError

try:
    from supabase import create_client
except ImportError:
    create_client = None

st.set_page_config(page_title="Nexora AI | Enterprise Intelligence", page_icon="✨", layout="wide")

st.markdown("""<style>
#MainMenu, footer {visibility: hidden;}
header {background: transparent !important;}
.stApp {background: radial-gradient(circle at top right, #1e1b4b 0%, #090d16 55%, #04060b 100%); color: #f8fafc;}
.block-container {padding-top: 1.5rem !important; max-width: 920px !important;}
[data-testid="stSidebar"] {background: rgba(15, 23, 42, 0.96) !important; border-right: 1px solid rgba(99, 102, 241, 0.28);}
[data-testid="stChatMessage"] {background: rgba(15, 23, 42, 0.82); border: 1px solid rgba(129, 140, 248, 0.25); border-radius: 16px; padding: 1rem 1.25rem;}
[data-testid="stChatMessage"] img {max-width: 185px !important; border-radius: 10px; margin-top: 8px;}
</style>""", unsafe_allow_html=True)

def get_secret(name, default=None):
    try:
        val = st.secrets.get(name)
        if val:
            return str(val).replace("\n", "").replace("\r", "").strip()
    except Exception:
        pass
    val = os.getenv(name, default)
    return str(val).replace("\n", "").replace("\r", "").strip() if val else default

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-2.5-flash"]
EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID", "")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET", "")
EBAY_ENV = (get_secret("EBAY_ENV", "production") or "production").lower()
SUPABASE_URL = get_secret("SUPABASE_URL", "")
SUPABASE_KEY = get_secret("SUPABASE_ANON_KEY", "")


if not GEMINI_API_KEY:
    st.error("⚠️ Please add GEMINI_API_KEY in Render Environment Variables or Streamlit Secrets.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=30000))

supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY) if (create_client and SUPABASE_URL and SUPABASE_KEY) else None

st.session_state.setdefault("company_name", "Nexora Enterprise")
st.session_state.setdefault("company_context", "24/7 autonomous enterprise AI support, global eBay product sourcing, and instant customer resolution.")
st.session_state.setdefault("ebay_searches_count", 0)
st.session_state.setdefault("local_logs", [])

def get_welcome_msg():
    return (
        f"Welcome to **{st.session_state.company_name}** powered by **Nexora AI** ✨\n\n"
        "Ask any business question in **100+ global languages**, or search **live eBay marketplace prices & inventory**."
    )

st.session_state.setdefault("messages", [{"role": "assistant", "content": get_welcome_msg()}])

def log_interaction(q_text, r_text):
    st.session_state.local_logs.insert(0, {"Time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "Company": st.session_state.company_name, "Query": q_text[:85], "Status": "Resolved"})
    if supabase_client:
        try:
            supabase_client.table("nexora_logs").insert({"company_name": st.session_state.company_name, "user_query": q_text, "ai_response": r_text}).execute()
        except Exception:
            pass

def _ebay_hosts():
    prod = "https://" + ".".join(["api", "ebay", "com"])
    sand = "https://" + ".".join(["api", "sandbox", "ebay", "com"])
    return (sand, prod + "/oauth/api_scope") if EBAY_ENV == "sandbox" else (prod, prod + "/oauth/api_scope")

def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET.")
    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]
    host, scope = _ebay_hosts()
    auth = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    resp = requests.post(f"{host}/identity/v1/oauth2/token", headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {auth}"}, data={"grant_type": "client_credentials", "scope": scope}, timeout=12)
    if not resp.ok:
        raise RuntimeError(f"Token Error ({resp.status_code}): {resp.text}")
    data = resp.json()
    st.session_state["ebay_token_cache"] = {"access_token": data["access_token"], "expires_at": time.time() + int(data.get("expires_in", 7200)) - 60}
    return data["access_token"]

def search_ebay_listings(query: str, limit: int = 3) -> str:
    """Search live eBay product listings by keyword."""
    st.session_state.ebay_searches_count += 1
    try:
        token = get_ebay_access_token()
        host, _ = _ebay_hosts()
        resp = requests.get(f"{host}/buy/browse/v1/item_summary/search", headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"}, params={"q": query, "limit": min(max(limit, 1), 10)}, timeout=12)
        if not resp.ok:
            return f"EBAY_API_ERROR ({resp.status_code}): {resp.text}"
        items = resp.json().get("itemSummaries", [])
        if not items:
            return f"No eBay listings found for '{query}'."
        results = []
        for item in items:
            p = item.get("price", {})
            title, img, link = item.get("title", "Item"), item.get("image", {}).get("imageUrl", ""), item.get("itemWebUrl", "")
            line = f"- **{title}** — **{p.get('value')} {p.get('currency')}**"
            if link:
                line += f" | [View on eBay]({link})"
            if img:
                line += f"\n  ![]({img})"
            results.append(line)
        return "\n\n".join(results)
    except Exception as e:
        return f"EBAY_API_ERROR: {str(e)}"
def stream_with_fallback(history):
    last_err = None
    sys_prompt = (
        f"You are Nexora AI, representing '{st.session_state.company_name}'. Profile: {st.session_state.company_context} "
        "Respond immediately, warmly, and naturally in the exact language the user writes in (English, Somali, Arabic, etc.). "
        "ALWAYS call `search_ebay_listings` whenever asked about any product, model, or price. "
        "Show exact titles, prices, images, and links returned by the tool without inventing URLs."
    )
    for model_name in GEMINI_MODELS:
        try:
            stream = st.session_state.gemini.models.generate_content_stream(
                model=model_name,
                contents=history,
                config=types.GenerateContentConfig(system_instruction=sys_prompt, tools=[search_ebay_listings]),
            )
            yielded = False
            for chunk in stream:
                if chunk.text:
                    yielded = True
                    yield chunk.text
            if yielded:
                return
        except APIError as err:
            last_err = err
            if err.code in (404, 429, 500, 503, 504):
                continue
            yield f"⚠️ **API Error ({err.code}):** {err.message}"
            return
        except Exception as e:
            last_err = e
            continue
    yield f"⚠️ **Error:** {str(last_err) if last_err else 'Please check GEMINI_API_KEY and try again.'}"

with st.sidebar:
    st.title("✨ Nexora AI")
    st.caption("ENTERPRISE SAAS PLATFORM")
    st.divider()
    quick_prompt = None
    st.subheader("⚡ Quick Demos")
    if st.button("📱 iPhone 16 Pro Max Pricing", use_container_width=True):
        quick_prompt = "Search iPhone 16 Pro Max prices on eBay"
    if st.button("💻 MacBook Pro M3 Deals", use_container_width=True):
        quick_prompt = "Search MacBook Pro M3 prices on eBay"
    if st.button("🤝 Enterprise Capabilities", use_container_width=True):
        quick_prompt = "How can Nexora AI transform our company's customer support?"
    st.divider()
    transcript = "\n\n".join([f"{m['role'].upper()}: {m['content']}" for m in st.session_state.messages])
    st.download_button("📥 Export Chat Report", data=transcript, file_name=f"nexora_{datetime.date.today()}.txt", use_container_width=True)
    if st.button("🗑️ Reset Chat", use_container_width=True):
        st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]
        st.rerun()
    st.divider()
    st.caption(f"🏢 **Client:** {st.session_state.company_name}")
    st.caption(f"☁️ **Database:** {'Connected (Supabase)' if supabase_client else 'Active (Session)'}")

with st.container(border=True):
    col_h1, col_h2 = st.columns([4, 1])
    with col_h1:
        st.subheader(f"✨ {st.session_state.company_name}")
        st.caption("Powered by Nexora AI • Autonomous Enterprise Support & Live eBay Marketplace")
    with col_h2:
        st.success("● Online")

tab_chat, tab_analytics, tab_settings = st.tabs(["💬 AI Support & Commerce", "📊 Enterprise Analytics", "🏢 Company Settings"])

with tab_chat:
    if len(st.session_state.messages) == 1:
        c1, c2, c3 = st.columns(3)
        with c1:
            with st.container(border=True):
                st.markdown("**🛍️ Live eBay Sourcing**\n\nReal-time global pricing, product images, and verified links.")
        with c2:
            with st.container(border=True):
                st.markdown("**🏢 White-Label Ready**\n\nCustom brand persona tailored to any company's policies.")
        with c3:
            with st.container(border=True):
                st.markdown("**🌍 100+ Global Languages**\n\nUltra-fast multilingual AI built for worldwide enterprises.")
    chat_box = st.container()
    with chat_box:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
                st.markdown(msg["content"])

with tab_analytics:
    m1, m2, m3 = st.columns(3)
    m1.metric("Total Inquiries", len([m for m in st.session_state.messages if m["role"] == "user"]), "100% Automated")
    m2.metric("Live eBay Lookups", st.session_state.ebay_searches_count, "Real-Time Sync")
    m3.metric("Uptime & SLA", "24/7", "Enterprise Cloud")
    st.divider()
    st.markdown("#### 📋 Customer Interaction Logs")
    if supabase_client:
        try:
            db_data = supabase_client.table("nexora_logs").select("created_at, company_name, user_query").order("id", desc=True).limit(15).execute()
            st.dataframe(db_data.data, use_container_width=True) if db_data.data else st.info("No cloud logs yet. Start chatting to populate Supabase analytics.")
        except Exception:
            if st.session_state.local_logs:
                st.dataframe(st.session_state.local_logs, use_container_width=True)
    elif st.session_state.local_logs:
        st.dataframe(st.session_state.local_logs, use_container_width=True)
    else:
        st.info("No interactions yet. Ask a question in the chat tab to see live analytics.")

with tab_settings:
    with st.form("company_settings_form"):
        new_name = st.text_input("Client Company Name", value=st.session_state.company_name)
        new_context = st.text_area("Company Knowledge Base & Policies", value=st.session_state.company_context, height=120)
        if st.form_submit_button("💾 Save & Apply Branding"):
            st.session_state.company_name = new_name.strip() or "Nexora Enterprise"
            st.session_state.company_context = new_context.strip()
            st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]
            st.success(f"✅ Branding updated for **{st.session_state.company_name}**!")
            time.sleep(0.5)
            st.rerun()

user_input = st.chat_input(f"Message {st.session_state.company_name} or search live eBay products...")
prompt = quick_prompt or user_input
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with chat_box:
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)
        with st.chat_message("assistant", avatar="✨"):
            history = [types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part.from_text(text=m["content"])]) for m in st.session_state.messages[1:]]
            reply = st.write_stream(stream_with_fallback(history))
    st.session_state.messages.append({"role": "assistant", "content": reply})
    log_interaction(prompt, reply)
    if quick_prompt:
        st.rerun()
        
                
