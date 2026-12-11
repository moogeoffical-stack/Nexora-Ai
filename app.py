import os
import streamlit as st
from google import genai
from google.genai import types

# 1. Page Config & Nexora Branding
st.set_page_config(page_title="Nexora AI", page_icon="🤖", layout="centered")

st.markdown("""
    <style>
    .nexora-header {
        font-size: 1.45rem !important;
        font-weight: 700;
        color: #1E3A8A;
        margin-bottom: 0.2rem;
    }
    .nexora-sub {
        font-size: 0.85rem;
        color: #64748B;
        margin-bottom: 1rem;
    }
    </style>
    <div class="nexora-header">🤖 Nexora AI — Customer Support</div>
    <div class="nexora-sub">ℹ️ Demo mode: order data is simulated for testing.</div>
""", unsafe_allow_html=True)

# 2. Mock Database (Sample Orders)
MOCK_ORDERS = {
    "NEX-101": {"status": "Shipped", "item": "Wireless Headphones", "delivery": "Expected tomorrow", "payment": "Paid"},
    "NEX-102": {"status": "Processing", "item": "Smart Watch", "delivery": "Ships in 2 days", "payment": "Paid"},
    "NEX-103": {"status": "Delivered", "item": "Laptop Stand", "delivery": "Delivered yesterday", "payment": "Paid"},
    "NEX-104": {"status": "Cancelled", "item": "USB-C Hub", "delivery": "N/A", "payment": "Refunded"},
    "NEX-105": {"status": "Pending Payment", "item": "Mechanical Keyboard", "delivery": "Awaiting payment", "payment": "Unpaid"},
}

def lookup_order(order_id: str) -> str:
    """Checks the simulated order database for a given order ID."""
    clean_id = order_id.strip().upper()
    if clean_id in MOCK_ORDERS:
        o = MOCK_ORDERS[clean_id]
        return f"Order {clean_id} found: Item={o['item']}, Status={o['status']}, Payment={o['payment']}, Delivery={o['delivery']}."
    return "Order not found. Please check the ID or contact a human agent."

# 3. Initialize Gemini Client
api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

system_instruction = """
You are Nexora AI, a professional, calm, and polite enterprise customer support assistant capable of serving any business globally.

STRICT RULES:
1. Language: Always reply in the exact language the customer uses.
2. No Fake Order Data: Whenever a user asks about an order ID, you MUST use the `lookup_order` tool. If the tool returns "Order not found", reply with: "Order not found. Please check the ID or contact a human agent." Never guess or accept fake order IDs.
3. No False Capability Claims: Never claim access to real external systems or integrations such as Shopify, SAP, Salesforce, or live databases. If asked, state clearly that you are running in demo mode with simulated order data.
4. No Invented Details: Never invent order, payment, tracking numbers, emails, or shipping addresses. Only use exact data returned by the `lookup_order` tool.
5. Human Handoff: If required data is missing, the issue is complex, or the customer is upset, do not guess. Offer to escalate and tell them to click "Talk to Agent" or connect with a human support specialist.
6. Security: Never ask the customer for passwords, PINs, or sensitive payment credentials.
7. Formatting: Keep replies well-structured, concise, and easy to read. Do not start with generic greetings unless appropriate.
"""

# 4. Session State Initialization
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Welcome to Nexora AI Customer Support! How can I help you today? *(Try sample IDs like `NEX-101` or `NEX-102`)*"
        }
    ]

if "quick_prompt" not in st.session_state:
    st.session_state.quick_prompt = None

# 5. Quick-Start Buttons
col1, col2, col3 = st.columns(3)
with col1:
    if st.button("📦 Track Order", use_container_width=True):
        st.session_state.quick_prompt = "I want to track my order."
with col2:
    if st.button("💸 Refund", use_container_width=True):
        st.session_state.quick_prompt = "I would like to request a refund."
with col3:
    if st.button("👤 Talk to Agent", use_container_width=True):
        st.session_state.quick_prompt = "I want to talk to a human agent."

# 6. Display Chat History & Feedback Buttons
for idx, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and idx > 0:
            st.feedback("thumbs", key=f"fb_{idx}")

# 7. Handle Input
user_input = st.chat_input("Ask a question or test an order ID (e.g. NEX-101)...")
prompt = user_input or st.session_state.quick_prompt

if prompt:
    st.session_state.quick_prompt = None
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            if "talk to a human agent" in prompt.lower() or "human agent" in prompt.lower():
                full_response = "I understand you'd like to speak with a human specialist. I am transferring your chat to our live support team now—an agent will be with you shortly. (Demo Mode: Ticket #SUP-884 created)."
                st.markdown(full_response)
            else:
                chat_history = [
                    types.Content(
                        role="user" if m["role"] == "user" else "model",
                        parts=[types.Part.from_text(text=m["content"])]
                    )
                    for m in st.session_state.messages
                ]

                with st.spinner("Nexora AI is typing..."):
                    def stream_response():
                        response = client.models.generate_content_stream(
                            model="gemini-3.5-flash-lite",
                            contents=chat_history,
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction,
                                tools=[lookup_order],
                                temperature=0.2,
                            ),
                        )
                        for chunk in response:
                            if chunk.text:
                                yield chunk.text

                    full_response = st.write_stream(stream_response())

            st.session_state.messages.append({"role": "assistant", "content": full_response})
            st.feedback("thumbs", key=f"fb_{len(st.session_state.messages)-1}")

        except Exception as e:
            st.error(f"Cilad ayaa dhacday: {e}")
            
