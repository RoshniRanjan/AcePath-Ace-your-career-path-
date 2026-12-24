import pandas as pd
import streamlit as st

from ui import current_resume, score_ring, upload_resume, use_sample_resume

st.caption("Upload your resume for a health score, an evidence check of every skill, and clear fixes. "
           "No job description needed.")

with st.container(border=True):
    upload = st.file_uploader("Upload a resume (PDF, DOCX or TXT, up to 5 MB)", type=["pdf", "docx", "txt"],
                              key="analyzer_upload")
    with st.container(horizontal=True):
        if st.button("Analyse resume", type="primary", icon=":material/document_scanner:",
                     disabled=upload is None, key="analyzer_go"):
            upload_resume(upload.name, upload.getvalue())
            st.rerun()
        if st.button("Use the sample resume", icon=":material/description:", key="analyzer_sample"):
            use_sample_resume()
            st.rerun()

resume = current_resume()
if not resume:
    st.stop()

health = resume["health"]
for warning in health.get("warnings", []):
    st.warning(warning)

left, right = st.columns([1, 2])
with left.card(resume["name"], icon=":material/description:", caption=f"Saved {resume['created'][:16]}"):
    label = "Strong" if health["score"] >= 80 else "Good" if health["score"] >= 60 else "Needs work"
    score_ring(health["score"], 100, label, alt=f"Resume score {health['score']} out of 100, {label.lower()}")
    for c in health["categories"]:
        st.progress(c["score"] / c["max"], text=f"{c['name']} · {c['score']}/{c['max']}")

with right:
    evidence_tab, fixes_tab, bullets_tab, sections_tab, text_tab = st.tabs(
        ["Evidence check", "Fixes", "Bullets to improve", "Sections and contact", "Resume text"])

    with evidence_tab:
        evidence = health["evidence"]
        used = [e for e in evidence if e["kind"] == "used"]
        with st.container(horizontal=True):
            st.metric("Skills found", len(evidence), border=True)
            st.metric("Proven by real work", len(used), border=True)
            st.metric("Only listed", len(evidence) - len(used), border=True)
        st.caption("Interviewers ask about every skill you list. A skill with no line showing how you "
                   "used it is hard to defend. Add proof, or be ready to explain it.")
        st.dataframe(pd.DataFrame([{
            "Skill": e["skill"],
            "Evidence": "✅ Used in work" if e["kind"] == "used" else "⚠️ Only listed",
            "Line from your resume": e["line"] or "",
        } for e in sorted(evidence, key=lambda e: e["kind"] == "used")]), hide_index=True,
            alt="Each skill on the resume and whether a line shows it being used")

    with fixes_tab:
        tips = [(c["name"], t) for c in health["categories"] for t in c["tips"]]
        if not tips:
            st.success("No fixes needed. Your resume covers the basics well.")
        for name, tip in tips:
            with st.container(border=True):
                st.caption(name)
                st.markdown(tip)

    with bullets_tab:
        if not health["bullets"]:
            st.success("No weak bullets found.")
        for b in health["bullets"]:
            with st.container(border=True):
                st.markdown(f"**Line {b['line']}:** {b['original']}")
                st.caption(" · ".join(b["reasons"]))
                if b.get("tip"):
                    st.markdown(f":material/lightbulb: {b['tip']}")

    with sections_tab:
        st.table({k: "✅ Found" if v else "❌ Missing" for k, v in health["sections"].items()},
                 border="horizontal", width="content")
        st.table({k: "✅ Found" if v else "❌ Missing" for k, v in health["contact"].items()},
                 border="horizontal", width="content")
        st.caption(f"{health['words']} words")

    with text_tab:
        st.caption("This is the text we read from your file. Fix anything that was read wrongly, or edit "
                   "your resume here, then save it as a new version.")
        text = st.text_area("Resume text", "\n".join(resume["lines"]), height=380,
                            key=f"resume_text_{resume['id']}")
        if st.button("Save as new version", icon=":material/save:", key=f"resume_save_{resume['id']}",
                     disabled=text.strip() == "\n".join(resume["lines"]).strip()):
            stem = resume["name"].rsplit(".", 1)[0].removesuffix(" (edited)")
            upload_resume(f"{stem} (edited).txt", text.encode("utf-8"))
            st.rerun()
