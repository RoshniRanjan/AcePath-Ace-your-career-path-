import streamlit as st

from ui import call, interview_question, prep_pack_button, report_picker

CORE = ["OOP", "DBMS", "Operating Systems", "Computer Networks", "Data Structures & Algorithms", "System Design"]

stats = call("GET", "/dashboard")
st.caption("Practise questions and get each answer scored. Answers are checked for the key points an "
           "interviewer listens for.")
with st.grid(3, min_column_width=160):
    st.metric("Questions answered", stats["practised"], border=True)
    st.metric("Average score", "–" if stats["practice_average"] is None else f"{stats['practice_average']}/10",
              border=True)
    readiness = None if stats["practice_average"] is None else round(stats["practice_average"] * 10)
    st.metric("Interview readiness", "–" if readiness is None else f"{readiness}%", border=True,
              help="Your average score, as a percentage. Keep practising to raise it.")

st.session_state.setdefault("interview_mode", "For a job")
mode = st.segmented_control("Practice type", ["For a job", "Core CS topics"], required=True,
                            key="interview_mode", label_visibility="collapsed")

if mode == "For a job":
    report = report_picker("Questions for this job", key="interview_report")
    if not report:
        st.stop()
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption("Questions come from the skills in this job. Skills you are missing are asked first.")
        prep_pack_button(report["id"], key=f"interview_pdf{report['id']}")
    for i, q in enumerate(report["questions"]):
        interview_question(q, key=f"job{report['id']}_{i}")
else:
    topic = st.pills("Topic", CORE, default="OOP", required=True, key="core_topic")
    st.caption("Common questions in campus placements and fresher interviews.")
    for q in call("GET", "/questions", params={"skill": topic}):
        interview_question(q, key=f"core_{q['id']}")
