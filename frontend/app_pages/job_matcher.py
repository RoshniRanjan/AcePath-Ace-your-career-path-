import pandas as pd
import streamlit as st

from ui import (ICON, add_to_tracker, call, go, job_details, need_resume, pct, prep_pack_button,
                recheck, sample_jobs, score_ring, show_plan)

resume = need_resume()
st.caption(f"Matching with **{resume['name']}**. Change it in the sidebar.")
st.session_state.setdefault("matcher_mode", "One job")
mode = st.segmented_control("Mode", ["One job", "Compare jobs"], required=True,
                            key="matcher_mode", label_visibility="collapsed")


def render_match(report: dict):
    for warning in report["warnings"]:
        st.warning(warning)
    st.subheader(report.get("title") or "Report")
    with st.container(horizontal=True):
        add_to_tracker(report)
        prep_pack_button(report["id"], key=f"pdf{report['id']}")
        if report.get("jd_lines"):
            recheck(report)
        st.button("Tailor resume for this job", icon=":material/auto_fix_high:", on_click=go,
                  args=("optimizer",), kwargs={"report_id": report["id"]}, key="to_optimizer")
        st.button("Practise interview", icon=":material/record_voice_over:", on_click=go,
                  args=("interview",), kwargs={"report_id": report["id"], "interview_mode": "For a job"},
                  key="to_interview")

    counts = {s: sum(r["status"] == s for r in report["skills"]) for s in ICON}
    before = st.session_state.get(f"before_{report['id']}")
    ring, cards = st.columns([1, 3], vertical_alignment="center")
    with ring:
        score_ring(report["score"], 100, "Job match",
                   alt=f"Job match {pct(report['score'])} for {report.get('title')}", height=190)
        if before is not None and report["score"] is not None:
            st.caption(f"{report['score'] - before:+d} points since the last check")
    with cards, st.grid(4, min_column_width=120):
        st.metric("Matched", counts["match"], border=True)
        st.metric("Similar", counts["partial"], border=True)
        st.metric("Missing", counts["missing"], border=True)
        ats = report.get("ats") or {}
        st.metric("ATS keywords", pct(ats.get("score")), border=True)

    skills_tab, gaps_tab, job_tab = st.tabs(["Skills and proof", "Skill gaps", "Job details"])
    with skills_tab:
        st.dataframe([{
            "Skill": r["skill"], "Status": ICON[r["status"]],
            "Type": "Required" if r["required"] else "Good to have",
            "Proof from your resume": f"Line {r['proof_line']}: {r['proof']}" if r["proof"] else "Not found",
            "Note": r["note"],
        } for r in report["skills"]], hide_index=True,
            alt="Each skill in the job post and the proof found in the resume")
    with gaps_tab:
        if not report["advice"]:
            st.success("No gaps found.")
        for a in report["advice"]:
            st.markdown(f"**{a['skill']}** ({'required' if a['required'] else 'good to have'}): {a['advice']}")
        missing = [r for r in report["skills"] if r["status"] == "missing"]
        if missing:
            st.subheader("One-week learning plans")
            for r in missing:
                with st.expander(f"{r['skill']} ({'required' if r['required'] else 'good to have'})",
                                 icon=":material/school:"):
                    show_plan(r["skill"], report["id"])
    with job_tab:
        st.caption("Read from the job post. Works with Naukri, LinkedIn and most Indian job portals.")
        job_details(report.get("job") or {})


if mode == "One job":
    with st.container(border=True):
        sample = st.checkbox("Use a sample Naukri-style job post", key="sample")
        jd = st.text_area("Paste the job description", height=170, disabled=sample, key="matcher_jd",
                          help="Copy the whole post. Experience, salary, location and notice period are read too.")
        if st.button("Match", type="primary", icon=":material/join_inner:", key="analyse"):
            text = sample_jobs()[0]["text"] if sample else jd
            if not text.strip():
                st.warning("Please paste a job description.")
                st.stop()
            with st.spinner("Reading, comparing and preparing questions..."):
                report = call("POST", "/analyze", data={"resume_id": resume["id"], "jd_text": text})
            st.session_state.report_id = report["id"]

    if st.session_state.get("report_id"):
        render_match({**call("GET", f"/reports/{st.session_state.report_id}")})

else:
    st.caption("Check your resume against up to 5 jobs to see which role fits best, and which skills "
               "would help with most of them.")
    sample = st.checkbox("Use 4 sample jobs", key="compare_sample")
    titles, texts = [], []
    if not sample:
        count = st.segmented_control("Number of jobs", [2, 3, 4, 5], default=3, required=True,
                                     key="compare_count")
        grid = st.grid(2 if count <= 2 else 3, min_column_width=280)
        for i in range(count):
            with grid.container(border=True):
                titles.append(st.text_input(f"Job {i + 1} title", key=f"cmp_title{i}",
                                            placeholder="e.g. Data Analyst at Example Ltd"))
                texts.append(st.text_area(f"Job {i + 1} description", key=f"cmp_text{i}", height=150))

    if st.button("Compare", type="primary", icon=":material/compare_arrows:", key="compare"):
        if sample:
            jobs = sample_jobs()
            titles, texts = [j["title"] for j in jobs], [j["text"] for j in jobs]
        elif sum(bool(t.strip()) for t in texts) < 2:
            st.warning("Please add at least 2 job descriptions.")
            st.stop()
        with st.spinner("Analysing each job..."):
            st.session_state.comparison = call("POST", "/compare", data={
                "resume_id": resume["id"], "jd_texts": texts, "titles": titles})

    result = st.session_state.get("comparison")
    if result:
        best = result["jobs"][0]
        st.success(f"{best['title']} matches {best['score'] or 0}% of what the job asks for.",
                   title=f"Best fit: {best['title']}", icon=":material/emoji_events:")
        table = pd.DataFrame([{
            "Rank": i + 1, "Job": j["title"], "Match": j["score"] or 0, "Matched": j["matched"],
            "Similar": j["similar"], "Missing (required)": j["missing_required"],
            "Missing (good to have)": j["missing_optional"], "Report": ":material/open_in_new: Open",
        } for i, j in enumerate(result["jobs"])])

        def open_compared():
            row = st.session_state.compare_click.row
            st.session_state.report_id = result["jobs"][row]["report_id"]
            st.session_state.matcher_mode = "One job"

        st.dataframe(table, hide_index=True, alt="Jobs ranked by how well the resume matches", column_config={
            "Match": st.column_config.ProgressColumn("Match", min_value=0, max_value=100, format="%d%%"),
            "Missing (required)": st.column_config.ListColumn(),
            "Missing (good to have)": st.column_config.ListColumn(),
            "Report": st.column_config.ButtonColumn("Report", on_click=open_compared, key="compare_click"),
        })
        st.subheader("Skills to learn next")
        if result["common_gaps"]:
            total = len(result["jobs"])
            for gap in result["common_gaps"]:
                with st.expander(f"{gap['skill']}: missing in {gap['jobs']} of {total} jobs",
                                 icon=":material/school:"):
                    show_plan(gap["skill"], best["report_id"])
        else:
            st.caption("No skill is missing in more than one job.")
