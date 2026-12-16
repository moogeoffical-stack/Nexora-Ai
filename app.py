
def ask_gemini(question: str, product_context: str = "") -> str:
    system_instruction = (
        f"You are Nexora AI, representing {st.session_state.company_name}. "
        f"Company policies: {st.session_state.company_context}\n"
        "You are a professional enterprise customer support assistant. "
        "Respond in the same language as the customer. "
        "Remember the conversation context. "
        "Never invent prices, orders, refunds, delivery updates, "
        "product listings or purchase links. "
        "Only use verified eBay information when provided. "
        "If information is unavailable, explain honestly."
    )

    history = []

    # Previous conversation, excluding the current question
    for message in st.session_state.messages[:-1]:
        role = "user" if message["role"] == "user" else "model"
        history.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=message["content"])]
            )
        )

    current_prompt = question

    if product_context:
        current_prompt += (
            "\n\nVerified eBay API results:\n" + product_context
        )

    history.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=current_prompt)]
        )
    )

    response = st.session_state.gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.3,
        ),
    )

    answer = getattr(response, "text", None)

    return answer.strip() if answer else (
        "I could not generate a response. Please try again."
    )
    
st.markdown("""
<style>
#MainMenu, footer {
    visibility: hidden;
}

header {
    background: transparent !important;
}

.stApp {
    background:
        radial-gradient(circle at 85% 5%, #312e81 0%, transparent 35%),
        linear-gradient(135deg, #050816, #0f172a 60%, #111827);
    color: #f8fafc;
}

.block-container {
    max-width: 1250px;
    padding-top: 1.5rem;
    padding-bottom: 3rem;
}

[data-testid="stSidebar"] {
    background: #0b1120;
    border-right: 1px solid #312e81;
}

[data-testid="stChatMessage"] {
    background: rgba(30, 41, 59, 0.75);
    border: 1px solid rgba(129, 140, 248, 0.25);
    border-radius: 18px;
    padding: 18px;
    margin-bottom: 12px;
}

.stButton > button {
    border-radius: 12px;
    border: 1px solid #6366f1;
    background: #1e1b4b;
    color: white;
    font-weight: 600;
    transition: 0.2s;
}

.stButton > button:hover {
    border-color: #a5b4fc;
    background: #312e81;
    color: white;
}

[data-testid="stMetric"] {
    background: rgba(30, 41, 59, 0.75);
    padding: 18px;
    border: 1px solid #3730a3;
    border-radius: 15px;
}

[data-testid="stTabs"] button {
    font-weight: 600;
}

.stTextInput input, .stTextArea textarea {
    background: #111827;
    color: white;
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "products": products,
    })

    save_interaction(prompt, answer)

    st.rerun()
