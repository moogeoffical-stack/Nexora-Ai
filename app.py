import os
import streamlit as st
from google import genai
from google.genai import types

# 1. Habaynta Bogga
st.set_page_config(page_title="Nexora AI", page_icon="🤖")
st.title("🤖 Nexora AI - Adeegga Macaamiisha")

# 2. Xidhiidhinta Gemini API
api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

# 3. Tilmaamaha Shirkadda (System Prompt kooban oo degdeg ah)
system_instruction = """
Waxaad tahay Nexora AI, kaaliyaha rasmiga ah ee adeegga macaamiisha (24/7) ee shirkadaha Telesom, Dahabshiil, iyo Somtel.
- Ku jawaab Af-Soomaali faseex ah, kooban, oo ixtiraam leh.
- Ka caawi macaamiisha adeegyada Zaad, eDahab, Internet-ka, iyo wicitaanada.
- Haddii lagu weydiiyo awooddaada (sida imisa shirkadood ayaad u shaqayn kartaa), ku jawaab: "Waxaan hal mar u adeegi karaa kumanaan macaamiil iyo shirkado badan oo kala duwan 24/7."
- Haddii lagu weydiiyo wax ka baxsan adeegyada shirkadaha (sida siyaasad ama xog guud), si edeb leh u dheh: "Waan ka xumahay, xogtaas hadda ma hayo, laakiin waxaan kaa caawin karaa adeegyada shirkadda."
"""

# 4. Kaydinta sheekada (Chat History)
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Ku soo dhowow Nexora AI ee loogu talagalay Telesom /"
                " Dahabshiil / Somtel. Sideen maanta kugu caawin karaa?"
            ),
        }
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 5. Qaybta Su'aasha iyo Jawaabta Degdegga ah (Streaming)
if prompt := st.chat_input("Qor su'aashaada ama hawsha shirkadda..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        # Function soo saaraya qoraalka isla marka la qoro (Streaming)
        def stream_response():
            response = client.models.generate_content_stream(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.3,  # Waxay ka dhigaysaa jawaabta mid degdeg ah oo xasilloon
                ),
            )
            for chunk in response:
                if chunk.text:
                    yield chunk.text

        full_response = st.write_stream(stream_response())

    st.session_state.messages.append(
        {"role": "assistant", "content": full_response}
)
    
