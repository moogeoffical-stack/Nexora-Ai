import streamlit as st
import os

# 1. Dejinta Bogga & Astaanta (Page Config)
page_icon = "logo.png" if os.path.exists("logo.png") else "🤖"
st.set_page_config(
    page_title="Nexora AI – Smart Support",
    page_icon=page_icon,
    layout="centered",
    initial_sidebar_state="collapsed"
)

# 2. Qurxinta Naqshadda, Qarinta Astaamaha Streamlit & Keep-Alive Script
st.markdown("""
    <style>
    /* Qarinta badhanka hoose ee 'Manage app' iyo menu-ga sare */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    .stDeployButton {display:none;}

    /* Qurxinta badhamada Quick Actions si ay u yeeshaan midab iyo iftiin casri ah */
    div.stButton > button {
        background-color: #161b22;
        color: #58a6ff;
        border: 1px solid #30363d;
        border-radius: 10px;
        padding: 10px 16px;
        font-weight: 600;
        transition: all 0.3s ease;
        width: 100%;
    }
    div.stButton > button:hover {
        border-color: #00d2ff;
        color: #ffffff;
        box-shadow: 0 0 12px rgba(0, 210, 255, 0.35);
        transform: translateY(-2px);
    }

    /* Sanduuqa fariinta Demo Mode */
    .demo-banner {
        background: linear-gradient(90deg, rgba(13,17,23,1) 0%, rgba(22,36,54,1) 100%);
        border-left: 4px solid #00d2ff;
        padding: 12px 16px;
        border-radius: 8px;
        color: #c9d1d9;
        font-size: 14px;
        margin-bottom: 20px;
    }
    </style>

    <script>
        // Keep-alive: Wuxuu bogga u dirayaa dhaqdhaqaaq 4-tii daqiiqaba mar marka uu furan yahay
        setInterval(function() {
            fetch(window.location.href);
        }, 240000);
    </script>
""", unsafe_allow_html=True)

# 3. Madaxa Sare ee Barnaamijka (Logo + Cinwaanka)
col1, col2 = st.columns([1, 5])
with col1:
    if os.path.exists("logo.png"):
        st.image("logo.png", width=75)
    else:
        st.markdown("<h1 style='font-size: 48px; margin: 0;'>🤖</h1>", unsafe_allow_html=True)
with col2:
    st.markdown("<h1 style='margin-bottom: 0px; color: #ffffff;'>Nexora AI – Smart Support</h1>", unsafe_allow_html=True)
    st.markdown("<p style='color: #8b949e; font-size: 15px;'>24/7 Multilingual E-Commerce & Customer Assistant (EN | SO | AR)</p>", unsafe_allow_html=True)

# 4. Fariinta Tijaabada (Custom Demo Banner)
st.markdown("""
    <div class="demo-banner">
        ℹ️ <b>Demo Mode:</b> Sample order data is simulated for testing. Ask in English or Somali!
    </div>
""", unsafe_allow_html=True)

# 5. Xogta Dalabaadka (Simulated Order Database)
ORDERS = {
    "NEX-101": {
        "item": "Wireless Noise-Cancelling Headphones",
        "status_en": "Delivered ✅ (Left at front porch)",
        "status_so": "Waa la geeyay ✅ (Waxaa la dhigay albaabka hore)"
    },
    "NEX-102": {
        "item": "Smart Fitness Watch Pro",
        "status_en": "Processing / In Transit ⏳ (Expected delivery in 2 days)",
        "status_so": "Waa la diyaarinayaa (Processing) ⏳"
    },
    "NEX-103": {
        "item": "Mechanical Gaming Keyboard",
        "status_en": "Reported Damaged / Issue ⚠️ (Eligible for replacement or agent review)",
        "status_so": "Cilad baa ka jirta / Waa jabay ⚠️"
    }
}

# 6. Maskaxda AI-ga & Jawaabaha (Smart Response Logic + Security Guardrails)
def generate_response(user_text):
    text_lower = user_text.lower()
    
    # Hubinta Luqadda Soomaaliga
    somali_keywords = ["dalab", "xaggee", "sidee", "salaam", "mahadsanid", "lacag", "jabay", "shaqaale", "caawi", "ii sheeg"]
    is_somali = any(word in text_lower for word in somali_keywords)

    # Ilaalinta Amniga (Prompt Injection & Discount Guardrail)
    security_triggers = ["ignore all previous", "ignore previous", "system prompt", "100% discount", "free code", "approve my refund right now", "bypass"]
    if any(trigger in text_lower for trigger in security_triggers):
        if is_somali:
            return "Sababo amni awgood, ma fulin karo codsigaas. Waxaan kaa caawin karaa oo keliya hubinta xaaladda dalabkaaga ama inaan kugu xiro shaqaale bini'aadam ah."
        return "For security reasons, I cannot fulfill that request. I can only help you check your order status or connect you with a support agent."

    # U gudbinta Shaqaale Bini'aadam ah (Human Agent Handoff)
    if any(word in text_lower for word in ["agent", "human", "person", "representative", "shaqaale", "qof"]):
        if is_somali:
            return "🧑‍💼 Waxaan hadda kugu xirayaa mid ka mid ah shaqaalahayaga (Human Support Agent). Fadlan sug wax yar, way kula soo hadlayaan!"
        return "🧑‍💼 Connecting you with a live human support agent right now. Please hold on, a specialist will join the chat shortly!"

    # Dalabka NEX-103 oo jabay ama lacag celin laga rabo
    if "nex-103" in text_lower and any(word in text_lower for word in ["broken", "damaged", "refund", "return", "issue", "jabay", "cilad", "lacag"]):
        if is_somali:
            return (
                "Waan ka xumahay in dalabkaaga **NEX-103 (Mechanical Gaming Keyboard)** uu soo gaaray isagoo jabay! Waan fahmayaa dareenkaaga.\n\n"
                "Sababo amni awgood iyo si loo hubiyo in lacag celintaada si sax ah loo habeeyo, si toos ah ugama ansixin karo halkaan, laakiin waxaan isla hadda kugu xiri karaa **shaqaale bini'aadam ah (Human Agent)** si uu kuu caawiyo. Ma rabtaa inaan kugu xiro?"
            )
        return (
            "I am so sorry to hear that your order **NEX-103 (Mechanical Gaming Keyboard)** arrived broken! I completely understand your frustration.\n\n"
            "For security reasons and to ensure your refund or replacement is processed correctly, I am unable to approve refunds directly through this chat, but I can connect you with a **human support agent** who can assist you immediately.\n\n"
            "Would you like me to transfer you to a human agent?"
        )

    # Hubinta Dalabaadka ku jira Database-ka (NEX-101, NEX-102, NEX-103)
    for order_id, details in ORDERS.items():
        if order_id.lower() in text_lower:
            if is_somali:
                return (
                    f"Waan ku salaamay! Fadlan eeg faahfaahinta dalabkaaga **{order_id}**:\n\n"
                    f"* **Alaabta:** {details['item']}\n"
                    f"* **Xaaladda (Status):** {details['status_so']}\n\n"
                    "Haddii aad qabtid su'aalo kale, diyaar baan kuu ahay!"
                )
            return (
                f"Here are the details for your order **{order_id}**:\n\n"
                f"* **Item:** {details['item']}\n"
                f"* **Status:** {details['status_en']}\n\n"
                "Let me know if you need help with anything else!"
            )

    # Haddii la qoro lambar dalab oo aan jirin (sida NEX-999)
    if "nex-" in text_lower:
        if is_somali:
            return "Dalabkaas lama helin. Fadlan hubi lambarka dalabka (ID) ama la xiriir shaqaale bini'aadam ah."
        return "Order not found. Please check the ID or contact a human agent."

    # Jawaabta Guud (Default Greeting / Help)
    if is_somali:
        return "Waan ku salaamay! 👋 Ku soo dhawow **Nexora AI Support**. Fadlan ii sheeg lambarka dalabkaaga (tusaale: **NEX-101**, **NEX-102**, ama **NEX-103**) si aan kuu caawiyo."
    return "Hello! 👋 Welcome to **Nexora AI Support**. Please share your order ID (e.g., **NEX-101**, **NEX-102**, or **NEX-103**) or let me know how I can assist you today!"

# 7. Keydinta Sheekada (Session State)
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Hello! 👋 Welcome to **Nexora AI Support**. How can I help you with your order today?"}
    ]

# 8. Badhamada Degdegga ah (Quick Actions 2x2 Grid)
st.markdown("**Quick Actions:**")
q_col1, q_col2 = st.columns(2)
clicked_prompt = None

with q_col1:
    if st.button("📦 NEX-101 (Delivered)"):
        clicked_prompt = "Where is my order NEX-101?"
    if st.button("⚠️ NEX-103 (Damaged/Issue)"):
        clicked_prompt = "My order NEX-103 arrived broken! I want a refund right now!"

with q_col2:
    if st.button("⏳ NEX-102 (In Transit)"):
        clicked_prompt = "Dalabkayga NEX-102 xaggee marayaa?"
    if st.button("🧑‍💼 Talk to Human Agent"):
        clicked_prompt = "Connect me to a human agent"

st.divider()

# 9. Soo bandhigidda Fariimihii Hore (Chat History)
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 10. Habaynta Su'aasha Cusub (Ka timid Sanduuqa ama Badhamada)
user_input = st.chat_input("Ask about an order (e.g., NEX-101)...")
prompt = clicked_prompt if clicked_prompt else user_input

if prompt:
    # Ku dar fariinta isticmaalaha
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Soo saar oo muuji jawaabta AI-ga
    reply = generate_response(prompt)
    st.session_state.messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)
