import pandas as pd
import streamlit as st

from ui import PAGES, call, current_resume, go, pct, short_role, use_sample_resume

d = call("GET", "/dashboard")
resume = current_resume()
st.caption("Your job search at a glance.")

if not resume:
    with st.card("Welcome to CareerPilot AI", icon=":material/rocket_launch:"):
        st.markdown("Three steps to get started:\n"
                    "1. **Add your resume** to get a health score and an evidence check of every skill.\n"
                    "2. **Match it with a job post** from Naukri, LinkedIn or a company site.\n"
                    "3. **Prepare**: tailor your resume, practise interview questions, and track applications.")
        with st.container(horizontal=True):
            st.page_link(PAGES["analyzer"], label="Upload your resume", icon=":material/upload_file:")
            if st.button("Try it with the sample resume", type="primary", icon=":material/description:"):
                use_sample_resume()
                st.rerun()
    st.stop()

health = resume["health"]
with st.grid(4, min_column_width=180):
    st.metric("Resume score", f"{health['score']}/100", border=True, height="stretch",
              help=f"Health of {resume['name']}, without a job description.")
    st.metric("Average job match", pct(d["average_match"]), border=True, height="stretch",
              help=f"Across {d['reports']} job report(s).")
    st.metric("ATS keyword score", pct(d["average_ats"]), border=True, height="stretch",
              help="How many exact words from the job posts your resume uses, on average.")
    st.metric("Applications", d["applications"], border=True, height="stretch",
              help=f"{d['reminders']} need action today · {d['interviews']} at test or interview · "
                   f"{d['offers']} offer(s)")

left, right = st.columns([3, 2])
with left.card("Match score over time", icon=":material/trending_up:"):
    if len(d["trend"]) >= 2:
        trend = pd.DataFrame(d["trend"])
        trend["Report"] = [f"#{i + 1} {short_role(t)[:18]}" for i, t in enumerate(trend["title"])]
        trend = trend.rename(columns={"score": "Match score (%)"})
        st.echarts_chart({
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": trend[["Report", "Match score (%)"]]},
            "xAxis": {"type": "category", "axisLabel": {"hideOverlap": True}},
            "yAxis": {"min": 0, "max": 100, "axisLabel": {"formatter": "{value}%"}},
            "series": [{"type": "line", "encode": {"x": "Report", "y": "Match score (%)"},
                        "symbolSize": 8, "areaStyle": {"opacity": 0.08}}],
        }, height=250, alt=f"Match score across {len(trend)} job reports, latest "
                           f"{trend['Match score (%)'].iloc[-1]}%")
    else:
        st.caption("Match your resume with at least two jobs to see a trend here.")
        st.page_link(PAGES["matcher"], label="Open Job Matcher", icon=":material/work:")

with right.card("Quick actions", icon=":material/bolt:"):
    st.page_link(PAGES["matcher"], label="Match with a new job", icon=":material/work:", width="stretch")
    st.page_link(PAGES["optimizer"], label="Tailor my resume", icon=":material/auto_fix_high:", width="stretch")
    st.page_link(PAGES["interview"], label="Practise interview questions", icon=":material/record_voice_over:",
                 width="stretch")
    st.page_link(PAGES["assistant"], label="Ask the AI Career Assistant", icon=":material/smart_toy:",
                 width="stretch")
    st.page_link(PAGES["tracker"], label=f"Job tracker · {d['reminders']} need action",
                 icon=":material/view_kanban:", width="stretch")

left, middle, right = st.columns(3)
with left.card("Resume health", icon=":material/health_and_safety:", caption=resume["name"]):
    for c in health["categories"]:
        st.progress(c["score"] / c["max"], text=f"{c['name']} · {c['score']}/{c['max']}")
    st.page_link(PAGES["analyzer"], label="See all fixes", icon=":material/arrow_forward:")

with middle.card("Recent job reports", icon=":material/description:"):
    if not d["recent"]:
        st.caption("No job reports yet.")
    for r in d["recent"]:
        st.button(f"{pct(r['score'])} · {r['title'][:38]}", key=f"dash_open{r['id']}", type="tertiary",
                  on_click=go, args=("matcher",), kwargs={"report_id": r["id"], "matcher_mode": "One job"})
    if d["best_match"]:
        st.caption(f"Best match so far: {short_role(d['best_match']['title'])} at {d['best_match']['score']}%")

with right.card("Interview practice", icon=":material/record_voice_over:"):
    st.metric("Questions answered", d["practised"])
    st.metric("Average score", "–" if d["practice_average"] is None else f"{d['practice_average']}/10")
    st.page_link(PAGES["interview"], label="Practise now", icon=":material/arrow_forward:")
