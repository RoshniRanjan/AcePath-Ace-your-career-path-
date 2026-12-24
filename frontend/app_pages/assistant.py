import uuid

import streamlit as st

from ui import PAGES, call, current_resume

SUGGESTIONS = {
    ":material/mic: Explain my project for an interview": "Pick my strongest project and explain it the way I "
        "should in an interview: the problem, what I built, the tech choices and one challenge.",
    ":material/edit: Improve my project descriptions": "Rewrite my project bullets to be clearer and stronger. "
        "Keep every fact the same and do not add numbers.",
    ":material/quiz: Ask me 10 questions about my resume": "Ask me 10 interview questions based on my resume, "
        "from easy to hard. Number them.",
    ":material/troubleshoot: Find weaknesses in my resume": "What are the 5 biggest weaknesses in my resume, "
        "and how do I fix each one?",
    ":material/school: Skills for a software developer role": "Which skills should I add next for a software "
        "developer role, based on what I already know? Give a short plan.",
}

health = call("GET", "/health")
resume = current_resume()

if health["llm"] == "off":
    st.info("The assistant writes free-form answers, so it needs an AI model. You can use a free Groq "
            "or Gemini key, or Ollama on your own laptop.", title="Connect an AI model to use the assistant",
            icon=":material/key:")
    st.page_link(PAGES["settings"], label="How to connect an AI model", icon=":material/settings:")
    st.chat_input("Connect an AI model to start chatting", disabled=True)
    st.stop()

st.session_state.setdefault("chat", [])
with st.container(horizontal=True, vertical_alignment="center"):
    st.caption(f"Answers use **{resume['name'] if resume else 'no resume'}**"
               + (" and the job report you choose." if resume else ". Add one in Resume Analyzer."))
    reports = call("GET", "/reports")
    options = [None] + [r["id"] for r in reports]
    names = {r["id"]: r["title"][:50] for r in reports}
    report_id = st.selectbox("Job context", options, format_func=lambda i: "No job" if i is None else names[i],
                             key="chat_report", width=320)
    if st.button("New chat", icon=":material/add_comment:", key="chat_clear", disabled=not st.session_state.chat):
        st.session_state.chat = []
        st.session_state.pop("chat_pills", None)     # so the last suggestion is not sent again
        st.rerun()

prompt = st.chat_input("Ask about your resume, projects or interviews", submit_mode="disable")

for msg in st.session_state.chat:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if not st.session_state.chat:
    suggestions = st.empty()
    picked = suggestions.pills("Try asking", list(SUGGESTIONS), label_visibility="collapsed", key="chat_pills")
    if picked:
        prompt = SUGGESTIONS[picked]
    if prompt:
        suggestions.empty()

if prompt:
    st.session_state.chat.append({"id": uuid.uuid4().hex, "role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            reply = call("POST", "/assistant", json={
                "messages": [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat],
                "resume_id": resume["id"] if resume else None, "report_id": report_id})["reply"]
        st.markdown(reply)
    st.session_state.chat.append({"id": uuid.uuid4().hex, "role": "assistant", "content": reply})
