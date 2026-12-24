import pandas as pd
import streamlit as st

from ui import PAGES, call, show_plan

data = call("GET", "/skill-gaps")
st.caption("Skills missing across every job you have checked. The ones most jobs ask for are the best "
           "to learn next.")

if not data["jobs"]:
    with st.container(border=True):
        st.markdown("**No jobs checked yet.** Match your resume with a few job posts first.")
        st.page_link(PAGES["matcher"], label="Open Job Matcher", icon=":material/work:")
    st.stop()

gaps = data["gaps"]
with st.grid(3, min_column_width=160):
    st.metric("Jobs checked", data["jobs"], border=True)
    st.metric("Different skills missing", len(gaps), border=True)
    st.metric("Most common gap", gaps[0]["skill"] if gaps else "None", border=True)

if not gaps:
    st.success("No missing skills across your jobs.", icon=":material/task_alt:")
    st.stop()

df = pd.DataFrame(gaps).rename(columns={"skill": "Skill", "missing_in": "Missing in (jobs)",
                                        "required_in": "Required in", "similar_in": "You know something similar"})
top = df.head(10).iloc[::-1]          # biggest bar at the top
with st.card("Top skill gaps", icon=":material/bar_chart:"):
    st.echarts_chart({
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "grid": {"left": 8, "right": 24, "top": 8, "bottom": 8, "containLabel": True},
        "dataset": {"source": top[["Skill", "Missing in (jobs)"]]},
        "xAxis": {"type": "value", "minInterval": 1},
        "yAxis": {"type": "category"},
        "series": [{"type": "bar", "encode": {"y": "Skill", "x": "Missing in (jobs)"}, "barMaxWidth": 18}],
    }, height=60 + 28 * len(top),
        alt=f"{df['Skill'].iloc[0]} is missing in the most jobs: {df['Missing in (jobs)'].iloc[0]} of {data['jobs']}")

st.dataframe(df, hide_index=True, alt="Every missing skill and how many jobs ask for it", column_config={
    "Missing in (jobs)": st.column_config.ProgressColumn(min_value=0, max_value=data["jobs"], format="%d"),
})

st.subheader("One-week learning plans")
skill = st.selectbox("Skill", df["Skill"], key="gap_skill")
with st.container(border=True):
    show_plan(skill, st.session_state.get("report_id"))
