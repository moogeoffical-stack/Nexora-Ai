
import os
import streamlit as st
from google import genai
from google.genai import types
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
# 2. CONFIGURATION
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
SUPABASE_KEY = get_secret("SUPABASE_ANON_KEY") or get_secret("SUPABASE_KEY")
GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM_INSTRUCTION = """
You are Nexora AI, a professional multilingual customer support assistant.

Rules:
1. Reply in the same language used by the customer.
2. Support Somali and English, as well as other languages.
3. Be polite, clear, helpful, and professional.
4. Never invent order information, company policies, prices, or tracking updates.
5. Never claim that you have contacted a human agent or completed an action unless the system confirms it.
6. If you do not know an answer, explain that clearly and recommend contacting the company's support team.
7. Protect customer privacy. Do not request passwords, payment card details, or sensitive credentials.
8. Keep answers concise and easy to understand.
"""

# =========================================================
# 3. SESSION STATE
# =========================================================

DEFAULT_STATE = {
    "supabase": None,
    "gemini": None,
    "user": None,
    "active_company_id": None,
    "active_conversation_id": None,
}

for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# 4. CLIENT CONNECTIONS
# =========================================================

def initialize_supabase():
    if st.session_state.supabase is not None:
        return st.session_state.supabase

    if not SUPABASE_URL or not SUPABASE_KEY:
        return None

    try:
        client = create_client(SUPABASE_URL, SUPABASE_KEY)
        st.session_state.supabase = client
        return client
    except Exception as error:
        st.error(f"Supabase connection failed: {error}")
        return None


def initialize_gemini():
    if st.session_state.gemini is not None:
        return st.session_state.gemini

    if not GEMINI_API_KEY:
        return None

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        st.session_state.gemini = client
        return client
    except Exception as error:
        st.error(f"AI connection failed: {error}")
        return None


# =========================================================
# 5. DESIGN
# =========================================================

st.markdown(
    """
    <style>
    .stApp {
        background: #07111f;
        color: #f1f5f9;
    }

    [data-testid="stSidebar"] {
        background: #0d1b2d;
    }

    .nexora-header {
        padding: 22px;
        border: 1px solid #1e3a5f;
        border-radius: 16px;
        background: linear-gradient(135deg, #10243d, #0b1728);
        margin-bottom: 20px;
    }

    .nexora-title {
        color: #60a5fa;
        font-size: 30px;
        font-weight: 800;
        margin-bottom: 5px;
    }

    .nexora-subtitle {
        color: #cbd5e1;
        font-size: 14px;
    }

    .nexora-card {
        background: #10243d;
        padding: 16px;
        border: 1px solid #1e3a5f;
        border-radius: 12px;
        margin-bottom: 12px;
    }

    div.stButton > button {
        border-radius: 9px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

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
# 6. CHECK CONFIGURATION
# =========================================================

missing = []

if not SUPABASE_URL:
    missing.append("SUPABASE_URL")

if not SUPABASE_KEY:
    missing.append("SUPABASE_ANON_KEY")

if not GEMINI_API_KEY:
    missing.append("GEMINI_API_KEY")

if missing:
    st.error("Missing required Streamlit Secrets: " + ", ".join(missing))
    st.info(
        "Ku dar furayaasha saxda ah qaybta App settings → Secrets "
        "ee Streamlit Cloud."
    )
    st.stop()

supabase = initialize_supabase()
gemini = initialize_gemini()

if supabase is None or gemini is None:
    st.error("Adeegyada Nexora AI lama xiriirin karin.")
    st.stop()


# =========================================================
# 7. AUTHENTICATION
# =========================================================

def get_user_id(user):
    if user is None:
        return None

    if isinstance(user, dict):
        return user.get("id")

    return getattr(user, "id", None)


def login_user(email, password):
    response = supabase.auth.sign_in_with_password(
        {
            "email": email.strip(),
            "password": password,
        }
    )

    if response.user is None:
        raise ValueError("Login failed. Hubi email-ka iyo password-ka.")

    st.session_state.user = response.user
    st.session_state.active_company_id = None
    st.session_state.active_conversation_id = None


def register_user(email, password):
    response = supabase.auth.sign_up(
        {
            "email": email.strip(),
            "password": password,
        }
    )

    if response.session and response.user:
        st.session_state.user = response.user
        st.session_state.active_company_id = None
        st.session_state.active_conversation_id = None
        return True

    return False


def logout_user():
    try:
        supabase.auth.sign_out()
    except Exception:
        pass

    st.session_state.user = None
    st.session_state.active_company_id = None
    st.session_state.active_conversation_id = None
    st.rerun()


if st.session_state.user is None:

    login_tab, signup_tab = st.tabs(["Login", "Create Account"])

    with login_tab:
        st.subheader("Welcome Back")

        with st.form("login_form"):
            email = st.text_input("Email address")
            password = st.text_input("Password", type="password")
            login_button = st.form_submit_button(
                "Login",
                use_container_width=True,
            )

        if login_button:
            if not email.strip() or not password:
                st.warning("Fadlan geli email iyo password.")
            else:
                try:
                    login_user(email, password)
                    st.success("Login successful.")
                    st.rerun()
                except Exception:
                    st.error(
                        "Login waa fashilmay. Hubi email-ka, password-ka "
                        "iyo xiriirka Supabase."
                    )

    with signup_tab:
        st.subheader("Create Your Account")

        with st.form("signup_form"):
            new_email = st.text_input("Business email")
            new_password = st.text_input(
                "Create password",
                type="password",
            )
            confirm_password = st.text_input(
                "Confirm password",
                type="password",
            )

            signup_button = st.form_submit_button(
                "Create Account",
                use_container_width=True,
            )

        if signup_button:
            if not new_email.strip() or not new_password:
                st.warning("Fadlan buuxi dhammaan meelaha.")
            elif new_password != confirm_password:
                st.warning("Labada password isma laha.")
            elif len(new_password) < 8:
                st.warning("Password-ku waa inuu ugu yaraan 8 xaraf noqdaa.")
            else:
                try:
                    logged_in = register_user(
                        new_email,
                        new_password,
                    )

                    if logged_in:
                        st.success("Account-ka waa la sameeyay.")
                        st.rerun()
                    else:
                        st.success(
                            "Account-ka waa la sameeyay. "
                            "Fadlan email-kaaga xaqiiji, kadib login samee."
                        )

                except Exception:
                    st.error(
                        "Account lama samayn karin. "
                        "Hubi email-ka ama isku day mar kale."
                    )

    st.stop()


# =========================================================
# 8. USER INFORMATION
# =========================================================

user_id = get_user_id(st.session_state.user)

if not user_id:
    st.error("User ID lama helin. Fadlan mar kale login samee.")
    logout_user()
    st.stop()

with st.sidebar:
    st.subheader("Nexora AI")
    st.caption("Enterprise Workspace")

    st.write("Account:")
    st.caption(
        getattr(st.session_state.user, "email", "Authenticated user")
    )

    if st.button("Logout", use_container_width=True):
        logout_user()


# =========================================================
# 9. COMPANY MANAGEMENT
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
    company_name = company_name.strip()

    if not company_name:
        raise ValueError("Company name is required.")

    response = (
        supabase.table("companies")
        .insert(
            {
                "name": company_name,
                "owner_user_id": user_id,
            }
        )
        .select("id, name")
        .execute()
    )

    if not response.data:
        raise RuntimeError("Company lama abuuri karin.")

    company = response.data[0]

    # SQL trigger-kaaga ayaa si otomaatig ah owner-ka
    # ugu daraya company_members table-ka.
    return company


st.subheader("Company Workspace")

try:
    companies = load_companies()
except Exception:
    st.error(
        "Shirkadaha lama soo qaadi karin. "
        "Hubi Supabase RLS policies iyo company membership."
    )
    st.stop()

with st.expander("➕ Create a New Company"):
    with st.form("create_company_form"):
        company_name = st.text_input("Company name")
        create_button = st.form_submit_button("Create Company")

    if create_button:
        try:
            company = create_company(company_name)
            st.session_state.active_company_id = company["id"]
            st.session_state.active_conversation_id = None
            st.success("Shirkadda waa la sameeyay.")
            st.rerun()
        except Exception as error:
            st.error(f"Company creation failed: {error}")

if not companies:
    st.info(
        "Weli shirkad kuma lihid workspace-kan. "
        "Samee shirkaddaada koowaad."
    )
    st.stop()

company_options = {
    company["id"]: company
    for company in companies
}

company_ids = list(company_options.keys())

if st.session_state.active_company_id not in company_ids:
    st.session_state.active_company_id = company_ids[0]

selected_company = st.selectbox(
    "Select Company",
    options=company_ids,
    index=company_ids.index(st.session_state.active_company_id),
    format_func=lambda company_id: (
        f"{company_options[company_id]['name']} "
        f"· {company_id[:8]}"
    ),
)

st.session_state.active_company_id = selected_company
company_id = selected_company

st.caption(
    f"Active company: {company_options[company_id]['name']}"
)


# =========================================================
# 10. CONVERSATION MANAGEMENT
# =========================================================

def create_conversation(company_id, customer_name, customer_email):
    response = (
        supabase.table("conversations")
        .insert(
            {
                "company_id": company_id,
                "customer_name": customer_name.strip() or None,
                "customer_email": customer_email.strip() or None,
                "status": "open",
            }
        )
        .select("id, company_id, status")
        .execute()
    )

    if not response.data:
        raise RuntimeError("Conversation lama abuuri karin.")

    return response.data[0]


def load_conversations(company_id):
    response = (
        supabase.table("conversations")
        .select(
            "id, company_id, customer_name, customer_email, "
            "status, created_at"
        )
        .eq("company_id", company_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def load_messages(company_id, conversation_id):
    response = (
        supabase.table("messages")
        .select("id, company_id, conversation_id, sender_role, content, created_at")
        .eq("company_id", company_id)
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=False)
        .execute()
    )

    return response.data or []


def save_message(company_id, conversation_id, sender_role, content):
    if sender_role not in ("customer", "assistant", "agent"):
        raise ValueError("Invalid sender role.")

    if not content or not content.strip():
        raise ValueError("Message cannot be empty.")

    # company_id waa muhiim: SQL schema-gaagu NOT NULL ayuu ka dhigay.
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

    return response.data


# =========================================================
# 11. CREATE CUSTOMER CONVERSATION
# =========================================================

with st.expander("➕ Start a New Customer Conversation"):
    with st.form("new_conversation_form"):
        customer_name = st.text_input("Customer name")
        customer_email = st.text_input("Customer email")

        start_button = st.form_submit_button(
            "Start Conversation",
            use_container_width=True,
        )

    if start_button:
        try:
            conversation = create_conversation(
                company_id,
                customer_name,
                customer_email,
            )

            st.session_state.active_conversation_id = conversation["id"]
            st.success("Conversation cusub waa la sameeyay.")
            st.rerun()

        except Exception as error:
            st.error(f"Conversation creation failed: {error}")


# =========================================================
# 12. CONVERSATION LIST
# =========================================================

try:
    conversations = load_conversations(company_id)
except Exception:
    st.error("Conversations lama soo qaadi karin.")
    st.stop()

st.divider()
st.subheader("Customer Conversations")

if not conversations:
    st.info("Weli customer conversation lama abuurin.")
    st.stop()

conversation_options = {
    conversation["id"]: conversation
    for conversation in conversations
}

conversation_ids = list(conversation_options.keys())

if st.session_state.active_conversation_id not in conversation_ids:
    st.session_state.active_conversation_id = conversation_ids[0]

selected_conversation_id = st.selectbox(
    "Choose a conversation",
    options=conversation_ids,
    index=conversation_ids.index(
        st.session_state.active_conversation_id
    ),
    format_func=lambda conversation_id: (
        f"{conversation_options[conversation_id].get('customer_name') or 'Customer'} "
        f"· {conversation_options[conversation_id]['status']} "
        f"· {conversation_id[:8]}"
    ),
)

st.session_state.active_conversation_id = selected_conversation_id
conversation_id = selected_conversation_id

active_conversation = conversation_options[conversation_id]

st.caption(
    f"Customer: {active_conversation.get('customer_name') or 'Not provided'}"
)

st.caption(
    f"Status: {active_conversation.get('status', 'open').upper()}"
)


# =========================================================
# 13. AI RESPONSE
# =========================================================

def generate_ai_response(message_history, current_message):
    contents = []

    for message in message_history:
        role = message.get("sender_role")
        content = message.get("content", "")

        if not content:
            continue

        if role == "customer":
            contents.append(
                {
                    "role": "user",
                    "parts": [{"text": content}],
                }
            )

        elif role in ("assistant", "agent"):
            contents.append(
                {
                    "role": "model",
                    "parts": [{"text": content}],
                }
            )

    contents.append(
        {
            "role": "user",
            "parts": [{"text": current_message}],
        }
    )

    response = gemini.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3,
            max_output_tokens=900,
        ),
    )

    answer = response.text

    if not answer or not answer.strip():
        raise RuntimeError("AI did not return a response.")

    return answer.strip()


# =========================================================
# 14. CHAT INTERFACE
# =========================================================

try:
    messages = load_messages(company_id, conversation_id)
except Exception:
    st.error("Messages lama soo qaadi karin.")
    st.stop()

for message in messages:
    role = message.get("sender_role")

    if role == "customer":
        display_role = "user"
    else:
        display_role = "assistant"

    with st.chat_message(display_role):
        st.write(message.get("content", ""))


# =========================================================
# 15. SEND CUSTOMER MESSAGE
# =========================================================

customer_message = st.chat_input(
    "Write a customer message..."
)

if customer_message:
    try:
        # Kaydi fariinta customer-ka.
        save_message(
            company_id,
            conversation_id,
            "customer",
            customer_message,
        )

        # Soo qaado history-ga cusub ee database-ka.
        updated_history = load_messages(
            company_id,
            conversation_id,
        )

        # Ka saar fariinta ugu dambaysa si aan laba jeer loogu darin.
        previous_history = updated_history[:-1]

        with st.spinner("Nexora AI is thinking..."):
            ai_answer = generate_ai_response(
                previous_history,
                customer_message,
            )

        # Kaydi jawaabta AI-ga.
        save_message(
            company_id,
            conversation_id,
            "assistant",
            ai_answer,
        )

        st.rerun()

    except Exception as error:
        st.error(
            "Fariinta ama jawaabta AI-ga way fashilantay. "
    
        st.error(
            "Fariinta ama jawaabta AI-ga way fashilantay. "
            "Fadlan hubi xiriirka iyo Secrets-ka."
        )
        st.caption(str(error))


# =========================================================
# 16. FOOTER
# =========================================================

st.divider()

st.markdown(
    """
    <div style="text-align:center; color:#94a3b8; padding:12px;">
        <strong>Nexora AI</strong><br>
        Universal Multilingual Customer Support<br>
        Powered by Google Gemini and Supabase
    </div>
    """,
    unsafe_allow_html=True,
        )
