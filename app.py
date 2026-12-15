import base64
import json
import os
import time
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Nexora AI | Enterprise Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed",
)

def get_secret(name, default=None):
    try:
        value = st.secrets.get(name)
        if value:
            return value
    except Exception:
        pass
    return os.getenv(name, default)

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")

EBAY_CLIENT_ID = get_secret("EBAY_CLIENT_ID")
EBAY_CLIENT_SECRET = get_secret("EBAY_CLIENT_SECRET")
EBAY_ENV = (get_secret("EBAY_ENV", "production") or "production").strip().lower()

if not GEMINI_API_KEY:
    st.error("Please add GEMINI_API_KEY in your Streamlit Secrets settings.")
    st.stop()

if "gemini" not in st.session_state:
    st.session_state.gemini = genai.Client(api_key=GEMINI_API_KEY)

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Welcome to **Nexora AI**! How can I assist you today? I can also search live **eBay** listings for you.",
        }
    ]

gemini = st.session_state.gemini

def _ebay_hosts():
    if EBAY_ENV == "sandbox":
        return "https://ebay.com", "https://ebay.com"
    return "https://ebay.com", "https://ebay.com"

def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError(
            "Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET in Streamlit Secrets."
        )

    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]

    _, api_host = _ebay_hosts()
    token_url = f"{api_host}/identity/v1/oauth2/token"
    basic_auth = base64.b64encode(
        f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode("utf-8")
    ).decode("utf-8")

    resp = requests.post(
        token_url,
        headers={
            "Authorization": f"Basic {basic_auth}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "client_credentials",
            "scope": "https://ebay.com",
        },
        timeout=15,
    )
    resp.raise_for_status()
    payload = resp.json()
    access_token = payload["access_token"]
    expires_in = int(payload.get("expires_in", 7200))

    st.session_state.ebay_token_cache = {
        "access_token": access_token,
        "expires_at": time.time() + max(60, expires_in - 120),
    }
    return access_token

def search_ebay_products(query: str, max_results: int = 5):
    try:
        token = get_ebay_access_token()
        _, api_host = _ebay_hosts()
        limit = max(1, min(int(max_results or 5), 10))

        resp = requests.get(
            f"{api_host}/buy/browse/v1/item_summary/search",
            headers={
                "Authorization": f"Bearer {token}",
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
                "Content-Type": "application/json",
            },
            params={
                "q": query,
                "limit": limit,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        items = []
        for summary in data.get("itemSummaries", [])[:limit]:
            price_obj = summary.get("price") or {}
            shipping_list = summary.get("shippingOptions") or []
            shipping_cost = None
            if shipping_list:
                sc = shipping_list[0].get("shippingCost") or {}
                if sc.get("value") is not None:
                    shipping_cost = f"{sc.get('value')} {sc.get('currency', '')}".strip()

            items.append(
                {
                    "title": summary.get("title"),
                    "price": f"{price_obj.get('value', 'N/A')} {price_obj.get('currency', '')}".strip(),
                    "shipping": shipping_cost or "See listing",
                    "condition": summary.get("condition", "N/A"),
                    "item_web_url": summary.get("itemWebUrl"),
                }
            )

        return json.dumps(
            {
                "query": query,
                "total": data.get("total", len(items)),
                "items": items,
            },
            ensure_ascii=False,
        )
    except Exception as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)
    with st.container(border=True):
    st.caption("✨ ENTERPRISE AI  |  🟢 SYSTEM ONLINE")
    st.title("🤖 Nexora AI")
    st.write(
        "Universal Multilingual Enterprise Customer Support — Intelligent AI assistant fluent in English, Somali, Arabic, and 100+ global languages, connected to eBay search."
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("⚡ Neural Engine", "Enterprise AI")
    c2.metric("🌍 Languages", "100+ Fluent")
    c3.metric("🛒 eBay Status", "Connected")

SYSTEM_INSTRUCTION = """
You are Nexora AI, a professional multilingual enterprise customer support assistant.
- Understand and respond fluently in the customer's language (English, Somali, Arabic, and 100+ languages).
- When a user asks to find, price-check, or search products/items on eBay, call `search_ebay_products`.
- Present eBay results clearly with title, price, condition, shipping info, and clickable markdown links when available.
- If `search_ebay_products` returns an `error` field, explain it clearly and helpfully in the user's language.
- Keep responses well-structured, accurate, polite, and easy to read.
"""

col1, col2 = st.columns([4, 1])
with col1:
    st.subheader("💬 Nexora AI Live Assistant")
with col2:
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Chat cleared! How can I assist you today?",
            }
        ]
        st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Ask Nexora AI any question or search eBay products...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        contents = []
        for m in st.session_state.messages:
            role = "user" if m["role"] == "user" else "model"
            if contents and contents[-1].role == role:
                contents[-1].parts[0].text += "\n" + m["content"]
            else:
                if not contents and role == "model":
                    continue
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=m["content"])],
                    )
                )

        models_to_try = [
            GEMINI_MODEL,
            "gemini-3.5-flash-lite",
            "gemini-3.5-flash",
            "gemini-3-flash-preview",
        ]
        models_to_try = list(dict.fromkeys(models_to_try))
        success = False
        last_error = None

        for current_model in models_to_try:
            try:
                config = types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.4,
                    max_output_tokens=2048,
                    tools=[search_ebay_products],
                )

                first_resp = gemini.models.generate_content(
                    model=current_model,
                    contents=contents,
                    config=config,
                )

                tool_calls = first_resp.function_calls or []
                if tool_calls:
                    turn_contents = list(contents)
                    if first_resp.candidates and first_resp.candidates[0].content:
                        turn_contents.append(first_resp.candidates[0].content)

                    fn_response_parts = []
                    for call in tool_calls:
                        if call.name == "search_ebay_products":
                            args = call.args or {}
                            tool_output = search_ebay_products(
                                query=args.get("query", ""),
                                max_results=args.get("max_results", 5),
                            )
                            fn_response_parts.append(
                                types.Part.from_function_response(
                                    name=call.name,
                                    response={"result": tool_output},
                                )
                            )

                    turn_contents.append(
                        types.Content(role="user", parts=fn_response_parts)
                    )

                    def tool_response_generator():
                        stream = gemini.models.generate_content_stream(
                            model=current_model,
                            contents=turn_contents,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                temperature=0.4,
                                max_output_tokens=2048,
                            ),
                        )
                        for chunk in stream:
                            if chunk.text:
                                yield chunk.text

                    reply = st.write_stream(tool_response_generator())
                else:
                    def direct_response_generator():
                        stream = gemini.models.generate_content_stream(
                            model=current_model,
                            contents=contents,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                temperature=0.4,
                                max_output_tokens=2048,
                            ),
                        )
                        for chunk in stream:
                            if chunk.text:
                                yield chunk.text

                    reply = st.write_stream(direct_response_generator())

                st.session_state.messages.append({"role": "assistant", "content": reply})
                success = True
                break

            except Exception as e:
                last_error = e
                err_str = str(e)
                if any(code in err_str for code in ["503", "UNAVAILABLE", "404", "NOT_FOUND"]):
                    time.sleep(0.5)
                    continue
                else:
                    st.error(f"An error occurred: {e}")
                    break

        if not success:
            if last_error:
                st.error(f"Could not connect to AI model: {last_error}")
            st.warning("Nexora AI is currently experiencing high traffic. Please send your message again in a few seconds.")
