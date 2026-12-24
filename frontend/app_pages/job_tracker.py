from datetime import date

import pandas as pd
import streamlit as st

from ui import STATUSES, call, go, prep_pack_button

apps = call("GET", "/applications")
statuses = [a["status"] for a in apps]
scores = [a["score"] for a in apps if a["score"] is not None]
st.caption("Every application in one place, with reminders for what to do next.")
with st.grid(5, min_column_width=140):
    st.metric("Applications", len(apps), border=True)
    st.metric("Applied", sum(s != "Saved" for s in statuses), border=True)
    st.metric("Tests and interviews", sum(s in ("Online test", "Interview") for s in statuses), border=True)
    st.metric("Offers", statuses.count("Offer"), border=True)
    st.metric("Average match", f"{round(sum(scores) / len(scores))}%" if scores else "–", border=True)

due = call("GET", "/applications/reminders")
if due:
    st.subheader(f"Needs action ({len(due)})")
    for r in due:
        with st.container(border=True):
            st.markdown(f"**{r['company']}** · {r['role']}")
            st.write(r["text"])
            with st.container(horizontal=True):
                if r["action"] == "follow_up":
                    with st.popover("Follow-up message", icon=":material/mail:"):
                        st.caption("Copy it, add your name and send it to the recruiter.")
                        st.code(r["message"], language=None, wrap_lines=True)
                    if st.button("Mark follow-up sent", key=f"followed{r['id']}", icon=":material/check:"):
                        call("POST", f"/applications/{r['id']}/followed-up")
                        st.rerun()
                if r["action"] == "prepare" and r["report_id"]:
                    st.button("Open report", key=f"rem_open{r['id']}", icon=":material/open_in_new:",
                              on_click=go, args=("matcher",),
                              kwargs={"report_id": r["report_id"], "matcher_mode": "One job"})
                    prep_pack_button(r["report_id"], key=f"rem_pdf{r['id']}")
elif apps:
    st.success("Nothing needs action today.", icon=":material/task_alt:")

with st.expander("Add an application", icon=":material/add:"):
    with st.form("add_app", clear_on_submit=True, border=False):
        left, middle, right = st.columns(3)
        company = left.text_input("Company")
        role = middle.text_input("Role")
        status = right.selectbox("Status", STATUSES)
        applied_on = left.date_input("Applied on", value=date.today())
        notes = st.text_area("Notes")
        if st.form_submit_button("Add", type="primary"):
            if company.strip() and role.strip():
                call("POST", "/applications", json={
                    "company": company.strip(), "role": role.strip(), "status": status,
                    "applied_on": applied_on.isoformat() if applied_on else None, "notes": notes})
                st.rerun()
            st.warning("Please add the company and the role.")

if not apps:
    st.caption("No applications yet. Match a job and press **Add to job tracker**, or add one above.")
    st.stop()

df = pd.DataFrame(apps)
df["applied_on"] = pd.to_datetime(df["applied_on"], errors="coerce").dt.date
df["report"] = [":material/open_in_new: Open" if r else "No report" for r in df["report_id"]]
ids, report_ids = df["id"].tolist(), df["report_id"].tolist()


def open_tracked():
    report_id = report_ids[st.session_state.tracker_click.row]
    if report_id:
        go("matcher", report_id=int(report_id), matcher_mode="One job")
    else:
        st.toast("This application has no report. Match the job first to get one.")


st.caption("Edit cells directly, select rows and press Delete to remove them, then save.")
st.data_editor(
    df[["company", "role", "status", "applied_on", "score", "notes", "report"]],
    key="tracker", num_rows="delete", hide_index=True, disabled=["score", "report"],
    alt="Your job applications, with status and match score",
    column_config={
        "company": st.column_config.TextColumn("Company", required=True),
        "role": st.column_config.TextColumn("Role", required=True),
        "status": st.column_config.SelectboxColumn("Status", options=STATUSES, required=True),
        "applied_on": st.column_config.DateColumn("Applied on", format="DD MMM YYYY"),
        "score": st.column_config.ProgressColumn("Match", min_value=0, max_value=100, format="%d%%"),
        "notes": st.column_config.TextColumn("Notes", width="large"),
        "report": st.column_config.ButtonColumn("Report", on_click=open_tracked, key="tracker_click"),
    })

edits = st.session_state.tracker
with st.container(horizontal=True):
    if st.button("Save changes", type="primary", icon=":material/save:", key="save_tracker",
                 disabled=not (edits["edited_rows"] or edits["deleted_rows"])):
        for row, change in edits["edited_rows"].items():
            call("PATCH", f"/applications/{ids[int(row)]}", json=change)
        for row in edits["deleted_rows"]:
            call("DELETE", f"/applications/{ids[row]}")
        st.rerun()
    st.download_button("Export CSV", df.drop(columns=["report"]).to_csv(index=False),
                       file_name="job_applications.csv", icon=":material/download:")
