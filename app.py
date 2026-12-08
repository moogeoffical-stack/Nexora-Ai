import os
import requests
import streamlit as st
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

    language = st.radio("Luqadda Jawaabta (Language)", ["Auto-Detect (Luqad Kasta)", "Af-Soomaali & English", "Af-Soomaali Kaliya", "English Only"])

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
    api_key = st.secrets.get("GROQ_API_KEY", "") if "GROQ_API_KEY" in st.secrets else st.text_input("API Key (Bilaash)", type="password")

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
        Luqadda la rabo: {language}. (Haddii Auto-Detect la doortay, ku jawaab isla luqadda uu macmiilku kula hadlo).
        U hadal si xirfad sare leh (Executive & Professional), cad, oo xushmad leh.
        Haddii xog dukumiinti ah lagu siiyay hoos, ku saley jawaabtaada xogtaas:
        --- XOGTA SHIRKADDA ---
        {doc_text[:15000]}
        -----------------------
        """

        if api_key:
            try:
                is_or = api_key.strip().startswith("sk-or-")
                url = "https://openrouter.ai" if is_or else "https://groq.com"
                model_name = "openrouter/free" if is_or else "llama-3.3-70b-versatile"
                
                res = requests.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {api_key.strip()}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://streamlit.app",
                        "X-Title": "Nexora AI"
                    },
                    json={
                        "model": model_name,
                        "messages": [
                            {"role": "system", "content": system_instruction},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.4
                    },
                    timeout=30
                )
                if res.status_code == 200 and res.text.strip():
                    data = res.json()
                    reply = data["choices"][0]["message"]["content"]
                else:
                    reply = f"Cilad server ({res.status_code}): {res.text[:200]}"
            except Exception as e:
                reply = f"Cilad ayaa dhacday: {e}"
        else:
            reply = "⚠️ Fadlan geli furaha API Key si AI-gu u shaqeeyo."

        st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
    
