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
    "gemini-3.5-flash-lite",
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
# 4. DESIGN (NEX 102 ULTRA-MODERN ENTERPRISE UI)
# =========================================================

st.markdown(
    """
    <style>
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
        color: #ffffff;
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
        border: 1px solid rgba(125, 211, 252, 0.25);
        border-radius: 16px;
        padding: 16px 18px;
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
