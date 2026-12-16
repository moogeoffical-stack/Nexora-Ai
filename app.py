def _ebay_hosts():
    domain = ".".join(["api", "ebay", "com"])
    sandbox_domain = ".".join(["api", "sandbox", "ebay", "com"])
    prod_host = "https://" + domain
    sandbox_host = "https://" + sandbox_domain
    scope = prod_host + "/oauth/api_scope"
    return (sandbox_host, scope) if EBAY_ENV == "sandbox" else (prod_host, scope)

def get_ebay_access_token():
    if not EBAY_CLIENT_ID or not EBAY_CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET.")
    cached = st.session_state.get("ebay_token_cache")
    if cached and cached.get("expires_at", 0) > time.time():
        return cached["access_token"]
    api_host, scope = _ebay_hosts()
    auth = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    resp = requests.post(
        f"{api_host}/identity/v1/oauth2/token",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {auth}"},
        data={"grant_type": "client_credentials", "scope": scope},
        timeout=15,
    )
    if not resp.ok:
        raise RuntimeError(f"Token Error ({resp.status_code}): {resp.text}")
    data = resp.json()
    st.session_state["ebay_token_cache"] = {
        "access_token": data["access_token"],
        "expires_at": time.time() + int(data.get("expires_in", 7200)) - 60,
    }
    return data["access_token"]

def search_ebay_listings(query: str, limit: int = 3) -> str:
    """Search live eBay product listings by keyword."""
    st.session_state.ebay_searches_count += 1
    try:
        token = get_ebay_access_token()
        api_host, _ = _ebay_hosts()
        resp = requests.get(
            f"{api_host}/buy/browse/v1/item_summary/search",
            headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
            params={"q": query, "limit": min(max(limit, 1), 10)},
            timeout=15,
        )
        if not resp.ok:
            return f"EBAY_API_ERROR ({resp.status_code}): {resp.text}"
        items = resp.json().get("itemSummaries", [])
        if not items:
            return f"No eBay listings found for '{query}'."
        results = []
        for item in items:
            p = item.get("price", {})
            title = item.get("title", "Item")
            img = item.get("image", {}).get("imageUrl", "")
            link = item.get("itemWebUrl", "")
            line = f"- **{title}** — **{p.get('value')} {p.get('currency')}**"
            if link:
                line += f" | [View on eBay]({link})"
            if img:
                line += f"\n  ![]({img})"
            results.append(line)
        return "\n\n".join(results)
    except Exception as e:
        return f"EBAY_API_ERROR: {str(e)}"

def generate_with_fallback(history):
    last_err = None
    sys_prompt = (
        f"You are Nexora AI, representing '{st.session_state.company_name}'. "
        f"Company Profile & Policy: {st.session_state.company_context} "
        "Always answer every question clearly, politely, and naturally in the user's language (Somali or English). "
        "ALWAYS call the `search_ebay_listings` tool whenever a user asks about any product, model, or price—never assume a product does not exist. "
        "When displaying eBay results, show the exact product titles, prices, images, and links returned by the tool. Never invent fake links or image URLs."
    )
    for model_name in GEMINI_MODELS:
        try:
            res = st.session_state.gemini.models.generate_content(
                model=model_name,
                contents=history,
                config=types.GenerateContentConfig(
                    system_instruction=sys_prompt,
                    tools=[search_ebay_listings],
                ),
            )
            return res.text or "No response generated."
        except APIError as err:
            last_err = err
            if err.code in (404, 429, 500, 503, 504):
                continue
            return f"⚠️ **API Error ({err.code}):** {err.message}"
        except Exception as e:
            return f"⚠️ **Error:** {str(e)}"
    return f"⚠️ **Model Error ({last_err.code if last_err else 'Timeout'}):** {last_err.message if last_err else 'Please try again.'}"
        with st.sidebar:
    st.markdown("""
    <div class="sidebar-brand">
        <div class="sidebar-title">✨ Nexora AI</div>
        <div class="sidebar-badge">ENTERPRISE SAAS PLATFORM</div>
    </div>
    """, unsafe_allow_html=True)

    page = st.radio(
        "Workspace Navigation",
        ["💬 AI Support & Commerce", "📊 Enterprise Analytics", "🏢 Company Settings"],
        label_visibility="collapsed"
    )

    st.markdown("---")
    quick_prompt = None
    if page == "💬 AI Support & Commerce":
        st.markdown("#### ⚡ Instant Corporate Demos")
        if st.button("📱 Qiimaha iPhone 16 Pro Max", use_container_width=True):
            quick_prompt = "Raadi qiimaha iPhone 16 Pro Max ee eBay"
        if st.button("💻 MacBook Pro M3 Deals", use_container_width=True):
            quick_prompt = "Search MacBook Pro M3 prices on eBay"
        if st.button("🤝 Adeegyada Shirkadda", use_container_width=True):
            quick_prompt = "Maxay yihiin adeegyada muhiimka ah ee shirkaddan iyo Nexora AI?"

        st.markdown("---")
        transcript = "\n\n".join([f"{m['role'].upper()}: {m['content']}" for m in st.session_state.messages])
        st.download_button(
            label="📥 Export Chat Report (.txt)",
            data=transcript,
            file_name=f"nexora_report_{datetime.date.today()}.txt",
            mime="text/plain",
            use_container_width=True
        )
        if st.button("🗑️ Reset Session", use_container_width=True):
            st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]
            st.rerun()

    st.markdown("---")
    db_status = "Connected (Cloud)" if supabase_client else "Active (Session Mode)"
    st.caption(f"• **Client:** {st.session_state.company_name}")
    st.caption(f"• **Database:** {db_status}")
    st.caption("• **Security:** TLS / Enterprise Grade")

st.markdown(f"""
<div class="nexora-header">
    <div>
        <div class="nexora-title">✨ {st.session_state.company_name}</div>
        <div class="nexora-subtitle">Powered by Nexora AI • Autonomous Support & Live eBay Intelligence</div>
    </div>
    <div class="status-pill">● System Operational</div>
</div>
""", unsafe_allow_html=True)

if page == "💬 AI Support & Commerce":
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
            st.markdown(msg["content"])

    if len(st.session_state.messages) == 1:
        st.markdown("""
        <div class="feature-grid">
            <div class="feature-card">
                <div class="feature-title">🛍️ Real-Time eBay Sourcing</div>
                <div class="feature-desc">Live global price comparison, verified merchant links, and instant product visuals.</div>
            </div>
            <div class="feature-card">
                <div class="feature-title">🏢 Custom Brand Persona</div>
                <div class="feature-desc">Tailored to any enterprise's policies, products, and customer support workflows.</div>
            </div>
            <div class="feature-card">
                <div class="feature-title">🌍 Native Somali & English</div>
                <div class="feature-desc">High-accuracy bilingual intelligence built for East African & global enterprises.</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    user_input = st.chat_input(f"Message {st.session_state.company_name} or search live eBay products...")
    prompt = quick_prompt or user_input

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)
        with st.chat_message("assistant", avatar="✨"):
            with st.spinner("✨ Nexora AI is processing..."):
                history = []
                for m in st.session_state.messages[1:]:
                    role_name = "model" if m["role"] == "assistant" else "user"
                    part = types.Part.from_text(text=m["content"])
                    history.append(types.Content(role=role_name, parts=[part]))
                reply = generate_with_fallback(history)
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        log_interaction(prompt, reply)
        if quick_prompt:
            st.rerun()

elif page == "📊 Enterprise Analytics":
    st.subheader("📊 Executive Performance & Support Metrics")
    total_queries = len([m for m in st.session_state.messages if m["role"] == "user"])

    st.markdown(f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Total Inquiries Handled</div>
            <div class="kpi-value">{total_queries}</div>
            <div class="kpi-sub">● 100% Automated Resolution</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Live eBay API Lookups</div>
            <div class="kpi-value">{st.session_state.ebay_searches_count}</div>
            <div class="kpi-sub">● Real-Time Inventory Sync</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Avg. Response Latency</div>
            <div class="kpi-value">1.4s</div>
            <div class="kpi-sub">● Enterprise SLA Compliant</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### 📋 Recent Customer Interaction Logs")
    if supabase_client:
        try:
            db_data = supabase_client.table("nexora_logs").select("created_at, company_name, user_query").order("id", desc=True).limit(15).execute()
            if db_data.data:
                st.dataframe(db_data.data, use_container_width=True)
            else:
                st.info("No cloud logs recorded yet. Start chatting to populate Supabase analytics.")
        except Exception as e:
            st.warning(f"Showing local session logs: {e}")
            if st.session_state.local_logs:
                st.dataframe(st.session_state.local_logs, use_container_width=True)
    else:
        if st.session_state.local_logs:
            st.dataframe(st.session_state.local_logs, use_container_width=True)
        else:
            st.info("No interactions yet in this session. Ask a question in the AI Support tab to see live analytics.")

elif page == "🏢 Company Settings":
    st.subheader("🏢 White-Label Enterprise Configuration")
    st.caption("Customize how Nexora AI represents a client company during live demonstrations.")

    with st.form("company_settings_form"):
        new_name = st.text_input("Client Company Name", value=st.session_state.company_name)
        new_context = st.text_area(
            "Company Knowledge Base & Policies",
            value=st.session_state.company_context,
            height=140,
            help="Enter return policies, shipping rules, working hours, or company services."
        )
        submitted = st.form_submit_button("💾 Save & Apply Branding")
        if submitted:
            st.session_state.company_name = new_name.strip() or "Nexora Enterprise"
            st.session_state.company_context = new_context.strip()
            st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]
            st.success(f"✅ Branding updated for **{st.session_state.company_name}**!")
            time.sleep(0.6)
            st.rerun()
                     
