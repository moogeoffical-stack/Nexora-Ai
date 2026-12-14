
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

# Use only the public anon/publishable key.
SUPABASE_KEY = (
    get_secret("SUPABASE_ANON_KEY")
    or get_secret("SUPABASE_PUBLISHABLE_KEY")
)

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-2.5-flash")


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
    missing.append("SUPABASE_ANON_KEY")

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

            except Exception:
                st.error(
                    "Login ma suuragelin. Hubi email-ka iyo password-ka."
                )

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
                        "Geli email sax ah iyo password ugu yaraan 6 xaraf ah."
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
                            "Hubi email-kaaga si aad account-ka u xaqiijiso, "
                            "kadibna login samee."
                        )

            except Exception:
                st.error(
                    "Account-ka lama samayn. Hubi email-ka iyo password-ka."
                )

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
            "id, company_id, customer_name, customer_email, "
            "status, created_at"
        )
        .eq("company_id", company_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


# =========================================================
# 12. MESSAGE FUNCTIONS
# =========================================================

def load_messages(company_id, conversation_id):
    response = (
        supabase.table("messages")
        .select("id, sender_role, content, created_at")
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
    response = (
        supabase.table("messages")
        .insert(
            {
                "company_id": company_id,
                "conversation_id": conversation_id,
                "sender_role": sender_role,
                "content": content,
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

Always communicate clearly and respectfully.
"""


def generate_ai_response(previous_messages, customer_message):

    contents = []

    for message in previous_messages:
        role = message.get("sender_role")
        content = message.get("content", "")

        if not content:
            continue

        if role == "customer":
            gemini_role = "user"

        elif role in ("assistant", "agent"):
            gemini_role = "model"

        else:
            continue

        contents.append(
            types.Content(
                role=gemini_role,
                parts=[
                    types.Part.from_text(text=content)
                ],
            )
        )

    contents.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=customer_message
                )
            ],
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
        company_name = st.text_input("Company Name")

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


if not companies:
    st.info(
        "Weli company kuma lihid workspace-kan. "
        "Samee company cusub si aad u bilowdo."
    )
    st.stop()


# Use company IDs instead of company names as dictionary keys.
# This prevents duplicate company names from mixing records.

company_by_id = {
    company["id"]: company
    for company in companies
}

company_ids = list(company_by_id.keys())

if st.session_state.company_id in company_ids:
    current_company_index = company_ids.index(
        st.session_state.company_id
    )
else:
    current_company_index = 0


selected_company_id = st.selectbox(
    "Select Company",
    company_ids,
    index=current_company_index,
    format_func=lambda company_id: company_by_id[company_id]["name"],
)

if selected_company_id != st.session_state.company_id:
    st.session_state.company_id = selected_company_id
    st.session_state.conversation_id = None
    st.rerun()


company_id = st.session_state.company_id

selected_company_name = company_by_id[company_id]["name"]

st.success(f"Active Workspace: {selected_company_name}")


# =========================================================
# 15. CUSTOMER CONVERSATIONS
# =========================================================

st.divider()
st.subheader("Customer Support Conversations")

with st.expander("Create Customer Conversation"):
    with st.form("conversation_form"):
        customer_name = st.text_input("Customer Name")

        customer_email = st.text_input(
            "Customer Email (Optional)"
        )

        create_conversation_button = st.form_submit_button(
            "Start Conversation",
            use_container_width=True,
        )

    if create_conversation_button:
        if not customer_name.strip():
            st.warning("Geli magaca customer-ka.")

        else:
            try:
                new_conversation = create_conversation(
                    company_id,
                    customer_name,
                    customer_email,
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


try:
    conversations = load_conversations(company_id)

except Exception as error:
    st.error("Conversations lama soo akhrin karin.")
    st.caption(str(error))
    st.stop()


if not conversations:
    st.info("Weli customer conversation ma jiro.")
    st.stop()


# Use conversation IDs to prevent duplicate labels from mixing records.

conversation_by_id = {
    conversation["id"]: conversation
    for conversation in conversations
}

conversation_ids = list(conversation_by_id.keys())

if st.session_state.conversation_id in conversation_ids:
    selected_conversation_index = conversation_ids.index(
        st.session_state.conversation_id
    )
else:
    selected_conversation_index = 0


def format_conversation(conversation_id):
    conversation = conversation_by_id[conversation_id]

    return (
        f"{conversation['customer_name']} "
        f"({conversation['status']}) "
        f"— {conversation_id[:8]}"
    )


selected_conversation_id = st.selectbox(
    "Select Customer Conversation",
    conversation_ids,
    index=selected_conversation_index,
    format_func=format_conversation,
)

if selected_conversation_id != st.session_state.conversation_id:
    st.session_state.conversation_id = selected_conversation_id
    st.rerun()


conversation_id = st.session_state.conversation_id


# =========================================================
# 16. CHAT DISPLAY AND CUSTOMER MESSAGES
# =========================================================

st.divider()
st.subheader("Nexora AI Customer Support")

try:
    messages = load_messages(
        company_id,
        conversation_id,
    )

except Exception as error:
    st.error("Messages lama soo akhrin karin.")
    st.caption(str(error))
    st.stop()


for message in messages:
    role = message.get("sender_role")

    if role == "customer":
        display_role = "user"
        display_name = "Customer"

    elif role == "assistant":
        display_role = "assistant"
        display_name = "Nexora AI"

    else:
        display_role = "assistant"
        display_name = "Support Agent"

    with st.chat_message(display_role):
        st.caption(display_name)
        st.write(message.get("content", ""))


customer_message = st.chat_input(
    "Write a customer message..."
)

if customer_message:
    try:
        # Load the existing conversation BEFORE saving
        # the new customer message.

        previous_history = load_messages(
            company_id,
            conversation_id,
        )

        # Save the new customer message.

        saved_customer_message = save_message(
            company_id,
            conversation_id,
            "customer",
            customer_message,
        )

        if not saved_customer_message:
            raise ValueError("Customer message lama kaydin.")

        # Generate the AI response using only previous history
        # plus the new customer message.

        with st.spinner("Nexora AI is thinking..."):
            ai_answer = generate_ai_response(
                previous_history,
                customer_message,
            )

        # Save the AI response.

        saved_ai_message = save_message(
            company_id,
            conversation_id,
            "assistant",
            ai_answer,
        )

        if not saved_ai_message:
            raise ValueError("AI response lama kaydin.")

        st.rerun()

    except Exception as error:
        st.error(
            "Fariinta ama jawaabta AI-ga way fashilantay. "
            "Fadlan hubi xiriirka iyo Secrets-ka."
        )
        st.caption(str(error))


# =================================================
