import os
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Nexora AI - Enterprise", page_icon="🏢")

st.title("🏢 Nexora AI — Telesom / Dahabshiil / Somtel")
st.caption("Waaxda: 24/7 Adeegga Macaamiisha (Customer Support) | Nidaamka Caqliga Sare ee Shirkadaha Waaweyn")
st.divider()

api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")

if not api_key:
    st.error("Fadlan ku dar GEMINI_API_KEY qaybta Secrets ee Streamlit.")
    st.stop()

client = genai.Client(api_key=api_key)

with st.sidebar:
    st.header("⚙️ Dejinta Shirkadda")
    company_name = st.selectbox("Dooro Shirkadda:", ["Telesom", "Dahabshiil", "Somtel", "Shirkad Kale"])
    company_info = st.text_area(
        "Xogta Shirkadda (Adeegyada, Qiimaha, Sharciyada):",
        value=f"{company_name} waxay bixisaa adeegyada isgaarsiinta, internet-ka xawaaraha sare, iyo adeegyada lacagaha mobile-ka (Zaad / eDahab) 24/7.",
        height=200
    )

system_instruction = f"""
Waxaad tahay Nexora AI, kaaliyaha rasmiga ah ee 24/7 ee shirkadda {company_name}.
U jawaab macaamiisha si xushmad leh, degdeg ah, oo xirfadeysan adigoo ku hadlaya LUQAD KASTA oo caalami ah oo uu macmiilku kugula soo hadlo (waxaad taqaannaa in ka badan 100 luqadood oo ay ku jiraan Af-Soomaali, Ingiriisi, Carabi, Faransiis, Shiineys, Turkiga, iyo kuwo kale).

Isticmaal xogtan hoose si aad uga jawaabto su'aalaha shirkadda:
---
{company_info}
---
Haddii macmiilku ku salaamo (sida 'Asc'), ugu jawaab salaan diiran oo weydii sida aad maanta u caawin karto.
Haddii macmiilku weydiiyo xog gaar ah oo aan kor ku xusnayn, si xushmad leh u dheh: 'Waan ka xumahay, xogtaas hadda ma hayo, laakiin waxaan kuu gudbinayaa shaqaalaha adeegga macaamiisha.'
"""

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Ku soo dhowow Nexora AI ee loogu talagalay Telesom / Dahabshiil / Somtel. Sideen maanta uga caawin karaa waaxda 24/7 Adeegga Macaamiisha (Customer Support)?"
        }
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Qor su'aashaada ama hawsha shirkadda..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.3,
                ),
            )
            st.markdown(response.text)
            st.session_state.messages.append({"role": "assistant", "content": response.text})
        except Exception as e:
            st.error(f"Cilad farsamo ayaa dhacday: {e}")

            
