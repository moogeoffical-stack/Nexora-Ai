    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="✨" if msg["role"] == "assistant" else "👤"):
            st.markdown(msg["content"])

    user_input = st.chat_input(f"Message {st.session_state.company_name} or search live eBay products...")
    prompt = quick_prompt or user_input
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)
        with st.chat_message("assistant", avatar="✨"):
            with st.spinner("⚡ Nexora AI is thinking..."):
                history = [
                    types.Content(
                        role="model" if m["role"] == "assistant" else "user",
                        parts=[types.Part.from_text(text=m["content"])],
                    )
                    for m in st.session_state.messages[1:]
                ]
                reply = generate_with_fallback(history)
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        log_interaction(prompt, reply)
        if quick_prompt:
            st.rerun()

with tab_analytics:
    m1, m2, m3 = st.columns(3)
    m1.metric("Total Inquiries", len([m for m in st.session_state.messages if m["role"] == "user"]), "100% Automated")
    m2.metric("Live eBay Lookups", st.session_state.ebay_searches_count, "Real-Time Sync")
    m3.metric("Uptime & SLA", "24/7", "Enterprise Cloud")
    st.divider()
    st.markdown("#### 📋 Customer Interaction Logs")
    if supabase_client:
        try:
            db_data = supabase_client.table("nexora_logs").select("created_at, company_name, user_query").order("id", desc=True).limit(15).execute()
            if db_data.data:
                st.dataframe(db_data.data, use_container_width=True)
            else:
                st.info("No cloud logs yet. Start chatting to populate Supabase analytics.")
        except Exception:
            if st.session_state.local_logs:
                st.dataframe(st.session_state.local_logs, use_container_width=True)
    elif st.session_state.local_logs:
        st.dataframe(st.session_state.local_logs, use_container_width=True)
    else:
        st.info("No interactions yet. Ask a question in the chat tab to see live analytics.")

with tab_settings:
    with st.form("company_settings_form"):
        new_name = st.text_input("Client Company Name", value=st.session_state.company_name)
        new_context = st.text_area("Company Knowledge Base & Policies", value=st.session_state.company_context, height=120)
        if st.form_submit_button("💾 Save & Apply Branding"):
            st.session_state.company_name = new_name.strip() or "Nexora Enterprise"
            st.session_state.company_context = new_context.strip()
            st.session_state.messages = [{"role": "assistant", "content": get_welcome_msg()}]
            st.success(f"✅ Branding updated for **{st.session_state.company_name}**!")
            time.sleep(0.5)
            st.rerun()
        
