import streamlit as st

from ui import TIP_ICON, cover_letter, pct, report_picker

st.caption("Tailor your resume to one job. Every suggestion uses only what is already in your resume.")
report = report_picker("Optimise for this job")
if not report:
    st.stop()

tailor_tab, ats_tab, bullets_tab, letter_tab = st.tabs(
    ["Tailor for this job", "ATS keywords", "Improve bullets", "Cover letter"])

with tailor_tab:
    tips = report.get("tailor")
    if tips is None:
        st.caption("This report is older than this feature. Match the job again to get suggestions.")
    elif not tips:
        st.success("Your resume is already well ordered for this job.")
    for t in tips or []:
        with st.container(border=True):
            st.markdown(f"{TIP_ICON.get(t['kind'], '')} **{t['title']}**")
            st.caption(t["detail"])

with ats_tab:
    ats = report.get("ats")
    if not ats:
        st.caption("This report is older than this feature. Match the job again to get the ATS check.")
    else:
        found = sum(k["found"] for k in ats["keywords"])
        with st.container(horizontal=True):
            st.metric("ATS keyword score", pct(ats["score"]), border=True)
            st.metric("Keywords found", f"{found} of {len(ats['keywords'])}", border=True)
        st.caption("Many companies filter resumes by the exact words in the job post before a person reads "
                   "them. Add a missing word only if it is true for you.")
        st.dataframe([{
            "Keyword": k["keyword"], "In your resume": "✅ Yes" if k["found"] else "❌ No",
            "Type": ("Required skill" if k["required"] else "Skill") if k["kind"] == "skill" else "Repeated word",
            "What to do": k["note"],
        } for k in ats["keywords"]], hide_index=True,
            alt="Keywords from the job post and whether the resume uses each one exactly")

with bullets_tab:
    if not report["bullets"]:
        st.success("No weak bullets found.")
    for b in report["bullets"]:
        with st.container(border=True):
            st.markdown(f"**Line {b['line']}:** {b['original']}")
            st.caption(" · ".join(b["reasons"]))
            st.markdown(f":material/lightbulb: {b['tip']}")
            if b["rewrite"]:
                st.success(b["rewrite"], title="Suggested rewrite (same facts)")
    if report["bullets"] and not any(b["rewrite"] for b in report["bullets"]):
        st.caption("Connect an AI model in Settings to get rewritten bullets. Rewrites that add a skill or "
                   "number are rejected automatically.")

with letter_tab:
    cover_letter(report)
