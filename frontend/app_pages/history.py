import pandas as pd
import streamlit as st

from ui import call, go, pct

st.caption("Every resume version and job report you have saved, and how your score changed.")
resumes_tab, reports_tab, progress_tab = st.tabs(["Resumes", "Job reports", "Progress"])

with resumes_tab:
    resumes = call("GET", "/resumes")
    if not resumes:
        st.caption("No resumes saved yet.")
    for r in resumes:
        current = r["id"] == st.session_state.get("resume_id")
        with st.container(border=True, horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{r['name']}**  \n{r['created'][:16]}")
            st.badge(f"{r['score']}/100", color="green" if r["score"] >= 70 else "orange" if r["score"] >= 50 else "red")
            if current:
                st.badge("Current", icon=":material/check:", color="primary")
            else:
                st.button("Use this", key=f"use_resume{r['id']}", on_click=st.session_state.update,
                          args=({"resume_id": r["id"]},))
            if st.button("", icon=":material/delete:", key=f"del_resume{r['id']}", help="Delete this resume"):
                call("DELETE", f"/resumes/{r['id']}")
                if current:
                    st.session_state.resume_id = None
                st.rerun()

with reports_tab:
    reports = call("GET", "/reports")
    if not reports:
        st.caption("No job reports yet.")
    for r in reports[:30]:
        with st.container(border=True, horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{r['title'][:70]}**  \n{r['created'][:16]}")
            st.badge(pct(r["score"]), color="gray")
            st.button("Open", key=f"open_report{r['id']}", icon=":material/open_in_new:", on_click=go,
                      args=("matcher",), kwargs={"report_id": r["id"], "matcher_mode": "One job"})
            if st.button("", icon=":material/delete:", key=f"del_report{r['id']}", help="Delete this report"):
                call("DELETE", f"/reports/{r['id']}")
                if st.session_state.get("report_id") == r["id"]:
                    st.session_state.report_id = None
                st.rerun()

with progress_tab:
    scored = [r for r in reports if r["score"] is not None]
    if not scored:
        st.caption("No reports yet.")
        st.stop()
    df = pd.DataFrame(scored).sort_values("id")
    summary = (df.groupby("title", sort=False)
                 .agg(checks=("id", "count"), first=("score", "first"), latest=("score", "last"),
                      latest_id=("id", "last"))
                 .reset_index().sort_values(["checks", "latest_id"], ascending=False))
    summary["change"] = summary["latest"] - summary["first"]

    st.caption("Your match score for the same job each time you re-check it with an updated resume "
               "(Job Matcher > Re-check with updated resume).")
    title = st.selectbox("Job", summary["title"], key="progress_job")
    picked = summary[summary["title"] == title].iloc[0]
    rows = df[df["title"] == title].reset_index(drop=True)
    rows["Check"] = [f"Check {i + 1} · {pd.to_datetime(c):%d %b}" for i, c in enumerate(rows["created"])]
    rows = rows.rename(columns={"score": "Match score (%)"})
    with st.grid(3, min_column_width=150):
        st.metric("First check", f"{int(picked['first'])}%", border=True)
        st.metric("Latest check", f"{int(picked['latest'])}%", border=True)
        st.metric("Change", f"{int(picked['change']):+d} points", border=True)
    if len(rows) < 2:
        st.info("Only one check so far. Re-check this job with an updated resume to add the next point.",
                icon=":material/info:")
    st.echarts_chart({
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": rows[["Check", "Match score (%)"]]},
        "xAxis": {"type": "category"},
        "yAxis": {"min": 0, "max": 100, "axisLabel": {"formatter": "{value}%"}},
        "series": [{"type": "line", "encode": {"x": "Check", "y": "Match score (%)"}, "symbolSize": 8}],
    }, alt=f"Match score for {title} over {len(rows)} checks, from {int(picked['first'])}% "
           f"to {int(picked['latest'])}%")
    st.dataframe(summary.drop(columns=["latest_id"]), hide_index=True,
                 alt="Every job checked, with first and latest match score", column_config={
        "title": "Job", "checks": "Checks",
        "first": st.column_config.ProgressColumn("First", min_value=0, max_value=100, format="%d%%"),
        "latest": st.column_config.ProgressColumn("Latest", min_value=0, max_value=100, format="%d%%"),
        "change": st.column_config.NumberColumn("Change", format="%+d points"),
    })
