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
