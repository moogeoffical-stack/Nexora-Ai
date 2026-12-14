import os
import re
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
