import os
import streamlit as st
from groq import Groq
from pypdf import PdfReader

st.set_page_config(
    page_title="Nexora AI | Enterprise Intelligence",
    page_icon="🏢",
    layout="wide"
)

with st.sidebar:
    st.title("🏢 Nexora AI")
    st.caption("Enterprise B2B AI Platform")
    st.divider()

    company_name = st.text_input("Magaca Shirkadda (Company Name)", value="Telesom / Dahabshiil / Somtel")
    
    department = st.selectbox(
        "Dooro Adeegga Shirkadda (Department)",
        [
            "24/7 Adeegga Macaamiisha (Customer Support)",
            "Xogta & Xeerarka Shirkadda (Knowledge Base)",
            "Otomatiga Hawlaha (Workflow Automation)",
            "Falanqaynta Ganacsiga (Business Intelligence)"
        ]
    )

    language = st.radio("Luqadda Jawaabta (Language)", ["Af-Soomaali & English", "Af-Soomaali Kaliya", "English Only"])

    st.divider()
    st.subheader("📄 Xogta Shirkadda (Upload Docs)")
    uploaded_file = st.file_uploader("Soo geli PDF ama TXT (Xeerarka/Qiimaha Shirkadda)", type=["pdf", "txt"])
    
    doc_text = ""
    if uploaded_file is not None:
        if uploaded_file.type == "application/pdf":
            reader = PdfReader(uploaded_file)
            for page in reader.pages:
                doc_text += page.extract_text() or ""
        else:
            doc_text = uploaded_file.read().decode("utf-8")
        st.success(f"Waa la akhriyey: {uploaded_file.name}")

    st.divider()
    api_key = st.secrets.get("GROQ_API_KEY", "") if "GROQ_API_KEY" in st.secrets else st.text_input("GROQ_API_KEY (Bilaash)", type="password")

st.title(f"🏢 Nexora AI — {company_name}")
st.markdown(f"**Waaxda:** `{department}` | *Nidaamka Caqliga Sare ee Shirkadaha Waaweyn*")
st.divider()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": f"Ku soo dhowow **Nexora AI** ee loogu talagalay **{company_name}**. Sideen maanta uga caawin karaa waaxda *{department}*?"}
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Qor su'aashaada ama hawsha shirkadda..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        system_instruction = f"""
        Waxaad tahay Nexora AI, kaaliye sare oo loogu talagalay shirkadaha waaweyn (Enterprise AI).
        Shirkadda aad u shaqaynayso: {company_name}.
        Waaxda aad joogto: {department}.
        Luqadda la rabo: {language}.
        U hadal si xirfad sare leh (Executive & Professional), cad, oo xushmad leh.
        Haddii xog dukumiinti ah lagu siiyay hoos, ku saley jawaabtaada xogtaas:
        --- XOGTA SHIRKADDA ---
        {doc_text[:15000]}
        -----------------------
        """

        if api_key:
            try:
                client = Groq(api_key=api_key)
                chat_completion = client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": prompt}
                    ],
                    model="llama-3.3-70b-versatile",
                    temperature=0.4,
                )
                reply = chat_completion.choices[0].message.content
            except Exception as e:
                reply = f"Cilad ayaa dhacday: {e}"
        else:
            reply = "⚠️ Fadlan geli furaha `GROQ_API_KEY` si AI-gu u shaqeeyo."

        st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
    
