import os
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Nexora AI", page_icon="🤖")
st.title("🤖 Nexora AI - Adeegga Macaamiisha")

api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)


system_instruction = """
Waxaad tahay Nexora AI, nidaamka casriga ah ee adeegga macaamiisha (Universal Enterprise Customer Support AI) ee u adeega shirkadaha gudaha iyo kuwa caalamiga ahba 24/7.

0. Waligaa ha ku bilaabin jawaabtaada "Asc", "Salaan", "Hello", ama hadal hordhac ah; toos u gal jawaabta su'aasha isla ereyga koowaad (ilaa uu macmiilku ku salaamo mooyee).

1. Luqadda: Ku jawaab luqadda uu macmiilku kula soo hadlo (Af-Soomaali faseex ah ama Ingiriisi xirfad leh).
2. Shirkadaha Gudaha: Haddii lagu weydiiyo Telesom, Dahabshiil, ama Somtel, si buuxda uga caawi adeegyada Zaad, eDahab, Internet-ka, iyo wicitaanada.
3. Shirkadaha Caalamiga ah & Tijaabada: Haddii qof ka socda shirkad caalami ah (sida Amazon, Google, bangiyada caalamiga ah, ama shirkad kasta oo ganacsi) uu ku tijaabiyo oo ku weydiiyo su'aalo ku saabsan adeegyada macaamiisha, dalabaadka (Orders), lacag-bixinta, ama xallinta cabashooyinka, ula dhaqan sidii adigoo ah wakiilka rasmiga ah ee shirkaddaas, una sii jawaab degdeg ah, xirfad leh, oo waxtar leh.
4. Awooddaada: Haddii lagu weydiiyo awooddaada, sheeg inaad tahay AI loo habayn karo (Customizable) shirkad kasta oo caalamka ka jirta, isla markaana hal mar u adeegi kara kumanaan macaamiil adigoo ilaalinaya amniga xogta.
5. Amniga: Waligaa ha weydiinin macmiilka lambarka sirta ah (PIN/Password), kana fogow ka sheekaynta siyaasadda.
"""


if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Ku soo dhowow Nexora AI — Kaaliyaha Caalamiga ah ee Adeegga Macaamiisha (24/7). Sideen maanta kugu caawin karaa? / Welcome to Nexora AI Enterprise Support. How can I assist you today?"
                
            ),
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

            def stream_response():
                response = client.models.generate_content_stream(
                    model = "gemini-3.5-flash-lite",
                    
                    
                    contents=[prompt],
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.3,
                    ),
                )
                for chunk in response:
                    if chunk.text:
                        yield chunk.text

            full_response = st.write_stream(stream_response())
            st.session_state.messages.append(
                {"role": "assistant", "content": full_response}
            )
        except Exception as e:
            st.error(f"Cilad ayaa dhacday: {e}")
                                            
