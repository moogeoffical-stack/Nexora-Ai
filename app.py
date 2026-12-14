import os
import re
import streamlit as st
# =========================================================
# 4. DESIGN (NEX 102 ULTRA-MODERN ENTERPRISE UI)
# =========================================================

st.markdown(
    """
    <style>
    @import url('https://googleapis.com');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }

    .stApp {
        background: radial-gradient(circle at 15% 15%, #112a4a 0%, #07101f 45%, #030712 100%);
        color: #f8fafc;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #091324 0%, #050b14 100%);
        border-right: 1px solid rgba(56, 189, 248, 0.2);
    }

    .nexora-hero {
        background: linear-gradient(135deg, rgba(15, 38, 68, 0.95) 0%, rgba(12, 74, 110, 0.88) 50%, rgba(30, 58, 138, 0.9) 100%);
        padding: 36px 32px;
        border-radius: 24px;
        border: 1px solid rgba(56, 189, 248, 0.45);
        box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.15);
        margin-bottom: 26px;
        position: relative;
        overflow: hidden;
    }

    .nex-top-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        align-items: center;
        margin-bottom: 16px;
    }

    .nex-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(56, 189, 248, 0.2);
        color: #7dd3fc;
        border: 1px solid rgba(56, 189, 248, 0.5);
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 0.8px;
        text-transform: uppercase;
    }

    .nex-badge-live {
        background: rgba(16, 185, 129, 0.2);
        color: #6ee7b7;
        border: 1px solid rgba(16, 185, 129, 0.45);
    }

    .nexora-title {
        font-size: 40px;
        font-weight: 800;
        background: linear-gradient(90deg, #ffffff 0%, #bae6fd 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: -0.8px;
        margin-bottom: 8px;
    }

    .nexora-subtitle {
        color: #e0f2fe;
        font-size: 16px;
        line-height: 1.6;
        max-width: 780px;
        margin-bottom: 24px;
    }

    .nex-stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
        gap: 14px;
    }

    .nex-stat-card {
        background: rgba(6, 14, 28, 0.72);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(125, 211, 252, 0.25);
        border-radius: 16px;
        padding: 16px 18px;
        transition: transform 0.2s ease, border-color 0.2s ease;
    }

    .nex-stat-card:hover {
        transform: translateY(-2px);
        border-color: rgba(56, 189, 248, 0.65);
    }

    .nex-stat-value {
        font-size: 20px;
        font-weight: 800;
        color: #38bdf8;
    }

    .nex-stat-label {
        font-size: 13px;
        color: #cbd5e1;
        margin-top: 4px;
    }

    div.stButton > button {
        background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%);
        color: #ffffff;
        border: 1px solid rgba(125, 211, 252, 0.35);
        border-radius: 12px;
        font-weight: 700;
        padding: 0.6rem 1.2rem;
        box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35);
        transition: all 0.2s ease;
    }

    div.stButton > button:hover {
        background: linear-gradient(135deg, #0369a1 0%, #1d4ed8 100%);
        box-shadow: 0 8px 25px rgba(2, 132, 199, 0.55);
        transform: translateY(-1px);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 5. HEADER & NEX 102 SHOWCASE
# =========================================================

st.markdown(
    """
    <div class="nexora-hero">
        <div class="nex-top-bar">
            <span class="nex-badge">✨ NEX 102 • ENTERPRISE AI</span>
            <span class="nex-badge nex-badge-live">● SYSTEM ONLINE</span>
        </div>
        <div class="nexora-title">🤖 Nexora AI</div>
        <div class="nexora-subtitle">
            Universal Multilingual Enterprise Customer Support — Nidaamka caqliga macmalka ah ee ganacsigaaga u adeegaya 24/7, kuna hadla Af-Soomaali, English, Carabi, iyo 100+ luqadood.
        </div>
        <div class="nex-stats-grid">
            <div class="nex-stat-card">
                <div class="nex-stat-value">⚡ NEX 102</div>
                <div class="nex-stat-label">Enterprise Neural Engine</div>
            </div>
            <div class="nex-stat-card">
                <div class="nex-stat-value">🌍 100+ Luqadood</div>
                <div class="nex-stat-label">Somali & Global Fluency</div>
            </div>
            <div class="nex-stat-card">
                <div class="nex-stat-value">🛡️ 24/7 Active</div>
                <div class="nex-stat-label">Jawaabo Degdeg ah & Sugan</div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

from supabase import create_client


# =========================================================
# 1. PAGE SETTINGS
# =========================================================

st.set_page_config(
    page_title="Nexora AI | Enterprise Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# =========================================================
# 2. SECRET MANAGEMENT
# =========================================================

def get_secret(name, default=None):
    try:
        value = st.secrets.get(name)
        if value:
            return value
    except Exception:
        pass

    return os.getenv(name, default)


SUPABASE_URL = get_secret("SUPABASE_URL")

SUPABASE_KEY = (
    get_secret("SUPABASE_ANON_KEY")
    or get_secret("SUPABASE_PUBLISHABLE_KEY")
)

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret(
    "GEMINI_MODEL",
    "gemini-2.5-flash",
)


# =========================================================
# 3. SESSION STATE
# =========================================================

defaults = {
    "supabase": None,
    "gemini": None,
    "user": None,
    "company_id": None,
    "conversation_id": None,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# 4. DESIGN
# =========================================================

st.markdown(
    """
    <style>
    .stApp {
        background-color: #08111f;
        color: #f8fafc;
    }

    [data-testid="stSidebar"] {
        background-color: #101c2e;
    }

    .nexora-header {
        background: linear-gradient(135deg, #10243e, #123c63);
        padding: 25px;
        border-radius: 16px;
        border: 1px solid #24527a;
        margin-bottom: 20px;
    }

    .nexora-title {
        font-size: 32px;
        font-weight: 800;
        color: white;
    }

    .nexora-subtitle {
        color: #bfdbfe;
        font-size: 15px;
    }

    div.stButton > button {
        border-radius: 9px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 5. HEADER
# =========================================================

st.markdown(
    """
    <div class="nexora-header">
        <div class="nexora-title">🤖 Nexora AI</div>
        <div class="nexora-subtitle">
            Universal Multilingual Enterprise Customer Support
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 6. CHECK SECRETS
# =========================================================

missing = []

if not SUPABASE_URL:
    missing.append("SUPABASE_URL")

if not SUPABASE_KEY:
    missing.append(
        "SUPABASE_ANON_KEY or SUPABASE_PUBLISHABLE_KEY"
    )

if not GEMINI_API_KEY:
    missing.append("GEMINI_API_KEY")

if missing:
    st.error("Secrets-ka soo socda ayaa maqan:")

    for item in missing:
        st.write(f"- {item}")

    st.stop()


# =========================================================
# 7. INITIALIZE CLIENTS
# =========================================================

try:
    if st.session_state.supabase is None:
        st.session_state.supabase = create_client(
            SUPABASE_URL,
            SUPABASE_KEY,
        )

    if st.session_state.gemini is None:
        st.session_state.gemini = genai.Client(
            api_key=GEMINI_API_KEY
        )

except Exception as error:
    st.error("Xiriirka adeegyada Nexora AI wuu fashilmay.")
    st.caption(str(error))
    st.stop()


supabase = st.session_state.supabase
gemini = st.session_state.gemini


# =========================================================
# 8. AUTHENTICATION FUNCTIONS
# =========================================================

def login_user(email, password):
    response = supabase.auth.sign_in_with_password(
        {
            "email": email,
            "password": password,
        }
    )

    if response.user:
        st.session_state.user = response.user
        return True

    return False


def register_user(email, password):
    response = supabase.auth.sign_up(
        {
            "email": email,
            "password": password,
        }
    )

    if response.session and response.user:
        st.session_state.user = response.user
        return True

    return False


def logout_user():
    try:
        supabase.auth.sign_out()
    finally:
        st.session_state.user = None
        st.session_state.company_id = None
        st.session_state.conversation_id = None


# =========================================================
# 9. LOGIN AND SIGNUP SCREEN
# =========================================================

if st.session_state.user is None:

    login_tab, signup_tab = st.tabs(
        ["Login", "Create Account"]
    )

    with login_tab:
        st.subheader("Welcome Back")

        with st.form("login_form"):
            email = st.text_input("Email Address")

            password = st.text_input(
                "Password",
                type="password",
            )

            login_button = st.form_submit_button(
                "Login",
                use_container_width=True,
            )

        if login_button:
            try:
                if not email.strip() or not password:
                    st.warning("Geli email iyo password.")

                else:
                    logged_in = login_user(
                        email.strip(),
                        password,
                    )

                    if logged_in:
                        st.success("Login successful!")
                        st.rerun()
                    else:
                        st.error("Login ma suuragelin.")

            except Exception as error:
                st.error(
                    "Login ma suuragelin. "
                    "Hubi email-ka iyo password-ka."
                )
                st.caption(str(error))

    with signup_tab:
        st.subheader("Create Your Account")

        with st.form("signup_form"):
            new_email = st.text_input("Email Address")

            new_password = st.text_input(
                "Create Password",
                type="password",
            )

            signup_button = st.form_submit_button(
                "Create Account",
                use_container_width=True,
            )

        if signup_button:
            try:
                if (
                    not new_email.strip()
                    or len(new_password) < 6
                ):
                    st.warning(
                        "Geli email sax ah iyo password "
                        "ugu yaraan 6 xaraf ah."
                    )

                else:
                    registered = register_user(
                        new_email.strip(),
                        new_password,
                    )

                    if registered:
                        st.success("Account-ka waa la sameeyay.")
                        st.rerun()

                    else:
                        st.info(
                            "Account-ka waa la codsaday. "
                            "Haddii email verification uu shaqaynayo, "
                            "xaqiiji email-ka kadibna login samee."
                        )

            except Exception as error:
                st.error(
                    "Account-ka lama samayn. "
                    "Hubi email-ka iyo password-ka."
                )
                st.caption(str(error))

    st.stop()


# =========================================================
# 10. COMPANY DATABASE FUNCTIONS
# =========================================================

def load_companies():
    response = (
        supabase.table("companies")
        .select("id, name, created_at")
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def create_company(company_name):
    user_id = st.session_state.user.id

    response = (
        supabase.table("companies")
        .insert(
            {
                "name": company_name.strip(),
                "owner_user_id": user_id,
            }
        )
        .execute()
    )

    return response.data[0] if response.data else None


# =========================================================
# 11. CONVERSATION FUNCTIONS
# =========================================================

def create_conversation(
    company_id,
    customer_name,
    customer_email=None,
):
    response = (
        supabase.table("conversations")
        .insert(
            {
                "company_id": company_id,
                "customer_name": customer_name.strip(),
                "customer_email": (
                    customer_email.strip()
                    if customer_email and customer_email.strip()
                    else None
                ),
                "status": "open",
            }
        )
        .execute()
    )

    return response.data[0] if response.data else None


def load_conversations(company_id):
    response = (
        supabase.table("conversations")
        .select(
            "id, company_id, customer_name, "
            "customer_email, status, created_at"
        )
        .eq("company_id", company_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def update_conversation_status(
    company_id,
    conversation_id,
    new_status,
):
    allowed_statuses = {
        "open",
        "pending",
        "closed",
    }

    if new_status not in allowed_statuses:
        raise ValueError("Conversation status sax ma aha.")
        response = (
        supabase.table("conversations")
        .update({"status": new_status})
        .eq("company_id", company_id)
        .eq("id", conversation_id)
        .select("id, status")
        .execute()
    )

    return response.data[0] if response.data else None


# =========================================================
# 12. MESSAGE FUNCTIONS
# =========================================================

def load_messages(company_id, conversation_id):
    response = (
        supabase.table("messages")
        .select(
            "id, sender_role, content, created_at"
        )
        .eq("company_id", company_id)
        .eq("conversation_id", conversation_id)
        .order("created_at")
        .execute()
    )

    return response.data or []


def save_message(
    company_id,
    conversation_id,
    sender_role,
    content,
):
    allowed_roles = {
        "customer",
        "assistant",
        "agent",
    }

    if sender_role not in allowed_roles:
        raise ValueError("Sender role sax ma aha.")

    if not content or not content.strip():
        raise ValueError("Fariintu waa madhan tahay.")

    response = (
        supabase.table("messages")
        .insert(
            {
                "company_id": company_id,
                "conversation_id": conversation_id,
                "sender_role": sender_role,
                "content": content.strip(),
            }
        )
        .execute()
    )

    return response.data[0] if response.data else None


# =========================================================
# 13. GEMINI AI RESPONSE
# =========================================================

SYSTEM_INSTRUCTION = """
You are Nexora AI, a professional multilingual
enterprise customer support assistant.

Your responsibilities:

- Help customers politely and professionally.
- Understand and respond in the customer's language.
- Support Somali and English, as well as other languages.
- Give clear, useful and accurate answers.
- Ask short questions when information is missing.
- Never invent order details, payments, refunds or tracking data.
- Never claim that an action has been completed unless it has.
- Never expose private company or customer information.
- If you cannot solve an issue, explain that human support may be needed.
- Do not claim access to company systems unless tools provide that access.
- Keep responses clear, helpful and respectful.

Always communicate in the language used by the customer.
"""


def generate_ai_response(
    previous_messages,
    customer_message,
    company_name=None,
):
    if not customer_message or not customer_message.strip():
        raise ValueError("Customer message waa madhan yahay.")

    system_instruction = SYSTEM_INSTRUCTION

    if company_name:
        system_instruction += (
            "\n\nCurrent company workspace: "
            + company_name
            + "\nUse this company name as context only. "
            "Do not invent company policies or business information."
        )

    grouped_messages = []

    for message in previous_messages:
        role = message.get("sender_role")
        content = message.get("content", "")

        if not content or not content.strip():
            continue

        if role == "customer":
            gemini_role = "user"

        elif role in ("assistant", "agent"):
            gemini_role = "model"

        else:
            continue

        if (
            grouped_messages
            and grouped_messages[-1]["role"] == gemini_role
        ):
            grouped_messages[-1]["text"] += (
                "\n" + content.strip()
            )
        else:
            grouped_messages.append(
                {
                    "role": gemini_role,
                    "text": content.strip(),
                }
            )

    while (
        grouped_messages
        and grouped_messages[0]["role"] == "model"
    ):
        grouped_messages.pop(0)

    new_customer_message = customer_message.strip()

    if (
        grouped_messages
        and grouped_messages[-1]["role"] == "user"
    ):
        grouped_messages[-1]["text"] += (
            "\n" + new_customer_message
        )
    else:
        grouped_messages.append(
            {
                "role": "user",
                "text": new_customer_message,
            }
        )

    contents = []

    for item in grouped_messages:
        contents.append(
            types.Content(
                role=item["role"],
                parts=[
                    types.Part.from_text(
                        text=item["text"]
                    )
                ],
            )
        )

    response = gemini.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.4,
            max_output_tokens=2048,
        ),
    )

    answer = response.text

    if not answer or not answer.strip():
        raise ValueError("Gemini ma soo celin jawaab.")

    return answer.strip()


# =========================================================
# 14. COMPANY WORKSPACE
# =========================================================

st.sidebar.title("Nexora AI Workspace")

st.sidebar.write(
    f"Account: {st.session_state.user.email}"
)

if st.sidebar.button(
    "Logout",
    use_container_width=True,
):
    logout_user()
    st.rerun()


st.subheader("Company Workspace")

try:
    companies = load_companies()

except Exception as error:
    st.error("Company data lama soo akhrin karin.")
    st.caption(str(error))
    st.stop()


with st.expander("Create a New Company"):
    with st.form("company_form"):
        company_name = st.text_input(
            "Company Name",
            max_chars=150,
        )

        create_company_button = st.form_submit_button(
            "Create Company",
            use_container_width=True,
        )

    if create_company_button:

        if not company_name.strip():
            st.warning("Geli magaca shirkadda.")

        else:
            try:
                created = create_company(company_name)

                if created:
                    st.session_state.company_id = created["id"]
                    st.session_state.conversation_id = None

                    st.success("Company waa la sameeyay.")
                    st.rerun()

                else:
                    st.error("Company lama samayn.")

            except Exception as error:
                st.error("Company lama samayn karin.")
                st.caption(str(error))


try:
    companies = load_companies()

except Exception as error:
    st.error("Company data dib looma soo akhrin karin.")
    st.caption(str(error))
    st.stop()


if not companies:
    st.info(
        "Weli company kuma lihid workspace-kan. "
        "Samee company cusub si aad u bilowdo."
    )
    st.stop()


company_by_id = {
    company["id"]: company
    for company in companies
    if company.get("id") and company.get("name")
}

company_ids = list(company_by_id.keys())

if not company_ids:
    st.info("Ma jiro company sax ah oo la heli karo.")
    st.stop()


if st.session_state.company_id not in company_ids:
    st.session_state.company_id = company_ids[0]
    st.session_state.conversation_id = None


current_company_index = company_ids.index(
    st.session_state.company_id
)


selected_company_id = st.selectbox(
    "Select Company",
    company_ids,
    index=current_company_index,
    format_func=lambda company_id: (
        company_by_id[company_id]["name"]
    ),
)


if selected_company_id != st.session_state.company_id:
    st.session_state.company_id = selected_company_id
    st.session_state.conversation_id = None
    st.rerun()


company_id = st.session_state.company_id

selected_company_name = company_by_id[company_id]["name"]

st.success(
    f"Active Workspace: {selected_company_name}"
)


# =========================================================
# 15. CUSTOMER CONVERSATIONS
# =========================================================

st.divider()
st.subheader("Customer Support Conversations")


with st.expander("Create Customer Conversation"):

    with st.form("conversation_form"):

        customer_name = st.text_input(
            "Customer Name",
            max_chars=100,
        )

        customer_email = st.text_input(
            "Customer Email (Optional)",
            max_chars=254,
        )

        create_conversation_button = st.form_submit_button(
            "Start Conversation",
            use_container_width=True,
        )

    if create_conversation_button:

        clean_name = customer_name.strip()
        clean_email = customer_email.strip()

        email_pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"

        if not clean_name:
            st.warning("Fadlan geli magaca customer-ka.")

        elif (
            clean_email
            and not re.match(email_pattern, clean_email)
        ):
            st.warning(
                "Fadlan geli email sax ah. "
                "Tusaale: name@domain.com"
            )

        else:
            try:
                new_conversation = create_conversation(
                    company_id,
                    clean_name,
                    clean_email or None,
                )

                if new_conversation:
                    st.session_state.conversation_id = (
                        new_conversation["id"]
                    )
                    st.success("Conversation waa la sameeyay.")
                    st.rerun()

                else:
                    st.error("Conversation lama samayn.")

            except Exception as error:
                st.error("Conversation lama samayn karin.")
                st.caption(str(error))


# =========================================================
# 16. SELECT CONVERSATION & SUPPORT CHAT
# =========================================================
try:
    conversations = load_conversations(company_id)
except Exception as error:
    st.error("Conversations-ka lama soo akhrin karin.")
    st.caption(str(error))
    st.stop()

if not conversations:
    st.info(
        "Weli ma jiraan wax conversations ah. "
        "Fadlan kor ka samee conversation cusub."
    )
    st.stop()

conv_by_id = {conv["id"]: conv for conv in conversations}
conv_ids = list(conv_by_id.keys())

if st.session_state.conversation_id not in conv_ids:
    st.session_state.conversation_id = conv_ids[0]

current_conv_index = conv_ids.index(
    st.session_state.conversation_id
)

selected_conv_id = st.selectbox(
    "Select Conversation",
    conv_ids,
    index=current_conv_index,
    format_func=lambda cid: (
        f"{conv_by_id[cid]['customer_name']} "
        f"({conv_by_id[cid]['status']})"
    ),
)

if selected_conv_id != st.session_state.conversation_id:
    st.session_state.conversation_id = selected_conv_id
    st.rerun()

active_conv = conv_by_id[st.session_state.conversation_id]

col1, col2 = st.columns([3, 1])

with col1:
    st.write(
        f"**Customer:** {active_conv['customer_name']} "
        f"| **Email:** {active_conv.get('customer_email') or 'N/A'}"
    )

with col2:
    statuses = ["open", "pending", "closed"]
    current_status_idx = (
        statuses.index(active_conv["status"])
        if active_conv["status"] in statuses
        else 0
    )
    new_status = st.selectbox(
        "Status",
        statuses,
        index=current_status_idx,
        key="status_selector",
    )

    if new_status != active_conv["status"]:
        try:
            update_conversation_status(
                company_id,
                active_conv["id"],
                new_status,
            )
            st.success("Status waa la cusboonaysiiyay.")
            st.rerun()
        except Exception as error:
            st.error("Status lama beddeli karin.")
            st.caption(str(error))

st.divider()

try:
    messages = load_messages(
        company_id,
        active_conv["id"],
    )
except Exception as error:
    st.error("Fariimaha lama soo akhrin karin.")
    st.caption(str(error))
    st.stop()

for msg in messages:
    role = msg["sender_role"]
    display_role = (
        "user" if role == "customer" else "assistant"
    )
    with st.chat_message(display_role):
        st.write(msg["content"])

prompt = st.chat_input(
    "Ku qor fariinta customer-ka halkan..."
)

if prompt:
    try:
        save_message(
            company_id,
            active_conv["id"],
            "customer",
            prompt,
        )

        with st.chat_message("user"):
            st.write(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Nexora AI ayaa ka jawaabaya..."):
                ai_reply = generate_ai_response(
                    messages,
                    prompt,
                    selected_company_name,
                )
                st.write(ai_reply)

        save_message(
            company_id,
            active_conv["id"],
            "assistant",
            ai_reply,
        )
        st.rerun()

    except Exception as error:
        st.error("Cillad ayaa dhacday markii fariinta la dirayay.")
        st.caption(str(error))
    
