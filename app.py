import os
import streamlit as st
from google import genai
from google.genai import types

# =========================================================
# 1. PAGE SETTINGS
# =========================================================

st.set_page_config(
    page_title="Nexora AI | NEX 102 Enterprise Support",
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

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not GEMINI_API_KEY:
    st.error("Fadlan ku dar GEMINI_API_KEY qaybta Streamlit Secrets.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(api_key=GEMINI_API_KEY)

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Asc! Ku soo dhawow **Nexora AI (NEX 102)**. Sidee baan ku caawin karaa maanta? / Welcome to Nexora AI! How can I help you today?"
        }
    ]

gemini = st.session_state.gemini

# =========================================================
# 3. ULTRA-MODERN DESIGN (NEX 102 PREMIUM UI)
# =========================================================

st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at 15% 15%, #112a4a 0%, #07101f 45%, #030712 100%);
        color: #f8fafc;
    }

    .nexora-hero {
        background: linear-gradient(135deg, rgba(15, 38, 68, 0.95) 0%, rgba(12, 74, 110, 0.88) 50%, rgba(30, 58, 138, 0.9) 100%);
        padding: 32px 28px;
        border-radius: 24px;
        border: 1px solid rgba(56, 189, 248, 0.45);
        box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.15);
        margin-bottom: 24px;
    }

    .nex-top-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        align-items: center;
        margin-bottom: 14px;
    }

    .nex-badge {
        display: inline-flex;
        align-items: center;
        background: rgba(56, 189, 248, 0.2);
        color: #7dd3fc;
        border: 1px solid rgba(56, 189, 248, 0.5);
        padding: 5px 14px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 0.8px;
    }

    .nex-badge-live {
        background: rgba(16, 185, 129, 0.2);
        color: #6ee7b7;
        border: 1px solid rgba(16, 185, 129, 0.45);
    }

    .nexora-title {
        font-size: 38px;
        font-weight: 800;
        color: #ffffff;
        letter-spacing: -0.8px;
        margin-bottom: 8px;
    }

    .nexora-subtitle {
        color: #e0f2fe;
        font-size: 16px;
        line-height: 1.6;
        margin-bottom: 22px;
    }

    .nex-stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 12px;
    }

    .nex-stat-card {
        background: rgba(6, 14, 28, 0.72);
        border: 1px solid rgba(125, 211, 252, 0.25);
        border-radius: 16px;
        padding: 14px 16px;
    }

    .nex-stat-value {
        font-size: 19px;
        font-weight: 800;
        color: #38bdf8;
    }

    .nex-stat-label {
        font-size: 13px;
        color: #cbd5e1;
        margin-top: 3px;
    }

    div.stButton > button {
        background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%);
        color: #ffffff;
        border: 1px solid rgba(125, 211, 252, 0.35);
        border-radius: 12px;
        font-weight: 700;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =========================================================
# 4. HERO BANNER & NEX 102 SHOWCASE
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
            Universal Multilingual Enterprise Customer Support — Kaaliyaha caqliga macmalka ah ee ku hadla Af-Soomaali, English, Carabi, iyo 100+ luqadood.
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
# 5. AI ENGINE & CHAT INTERFACE
# =========================================================

SYSTEM_INSTRUCTION = """
You are Nexora AI (NEX 102), a professional multilingual enterprise customer support assistant.
- Understand and respond fluently in the customer's language (Somali, English, Arabic, and 100+ languages).
- Give clear, accurate, polite, and helpful answers.
- Keep responses well-structured and easy to read.
"""

col1, col2 = st.columns([4, 1])
with col1:
    st.subheader("💬 Nexora AI Live Assistant")
with col2:
    if st.button("🗑️ Nadiifi Chat-ka", use_container_width=True):
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Chat-ka waa la nadiifiyay! Sidee baan ku caawin karaa maanta?"
            }
        ]
        st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Weydii Nexora AI su'aal kasta (Af-Soomaali ama English)...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Nexora AI (NEX 102) ayaa ka fikiraya..."):
            try:
                contents = []
                for m in st.session_state.messages:
                    role = "user" if m["role"] == "user" else "model"
                    if contents and contents[-1].role == role:
                        contents[-1].parts[0].text += "\n" + m["content"]
                    else:
                        if not contents and role == "model":
                            continue
                        contents.append(
                            types.Content(
                                role=role,
                                parts=[types.Part.from_text(text=m["content"])],
                            )
                        )

                response = gemini.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        temperature=0.4,
                        max_output_tokens=2048,
                    ),
                )
                reply = response.text.strip()
                st.markdown(reply)
                st.session_state.messages.append({"role": "assistant", "content": reply})

            except Exception as e:
                st.error(f"Cillad ayaa dhacday: {e}")
    
