"""Pieces shared by every page: API calls, navigation and reusable views."""
import json
import os
import re
from datetime import date
from pathlib import Path

import httpx
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")
DATA = Path(__file__).resolve().parent.parent / "data"
ICON = {"match": "✅ Match", "partial": "🟡 Similar", "missing": "❌ Missing"}
STATUSES = ["Saved", "Applied", "Online test", "Interview", "Offer", "Rejected"]
JOB_FIELDS = {"experience": ":material/work_history: Experience", "freshers": ":material/school: Freshers",
              "salary": ":material/payments: Salary", "location": ":material/location_on: Location",
              "work_mode": ":material/home_work: Work mode", "notice": ":material/event: Notice period",
              "education": ":material/workspace_premium: Education"}
TIP_ICON = {"move": ":material/vertical_align_top:", "summary": ":material/short_text:",
            "prove": ":material/fact_check:", "shorten": ":material/compress:"}

PAGES = {
    "dashboard": "app_pages/dashboard.py", "analyzer": "app_pages/resume_analyzer.py",
    "matcher": "app_pages/job_matcher.py", "optimizer": "app_pages/resume_optimizer.py",
    "gaps": "app_pages/skill_gaps.py", "assistant": "app_pages/assistant.py",
    "interview": "app_pages/mock_interview.py", "tracker": "app_pages/job_tracker.py",
    "history": "app_pages/history.py", "settings": "app_pages/settings.py",
}


# ---------------------------------------------------------------- backend calls
def call(method: str, path: str, **kwargs):
    try:
        reply = httpx.request(method, API + path, timeout=300, **kwargs)
    except httpx.HTTPError:
        st.error("The backend is not running. Start it with: uvicorn app.main:app --reload")
        st.stop()
    if reply.is_error:
        try:
            detail = reply.json().get("detail")
        except ValueError:
            detail = reply.text
        st.error(detail if isinstance(detail, str) else "Something went wrong. Check your input.")
        st.stop()
    return reply.json()


def go(page: str, **values):
    """Callback: store values in session state, then open another page."""
    st.session_state.update(values)
    st.session_state.goto = PAGES[page]


# ---------------------------------------------------------------- resume and report
def current_resume() -> dict | None:
    resume_id = st.session_state.get("resume_id")
    if resume_id is None:
        return None
    try:
        reply = httpx.get(f"{API}/resumes/{resume_id}", timeout=60)
    except httpx.HTTPError:
        return call("GET", f"/resumes/{resume_id}")      # shows the "backend not running" error
    if reply.status_code == 404:
        st.session_state.resume_id = None
        return None
    return reply.json()


def upload_resume(name: str, data: bytes) -> dict:
    with st.spinner("Reading your resume..."):
        saved = call("POST", "/resumes", files={"resume": (name, data)})
    st.session_state.resume_id = saved["id"]
    return saved


def use_sample_resume():
    upload_resume("sample_resume.txt", (DATA / "sample_resume.txt").read_bytes())


def need_resume() -> dict:
    """The current resume, or stop the page with a way to add one."""
    resume = current_resume()
    if resume:
        return resume
    with st.container(border=True):
        st.markdown("**First, add your resume.** Every page uses it, so you only upload once.")
        with st.container(horizontal=True):
            st.page_link(PAGES["analyzer"], label="Upload in Resume Analyzer", icon=":material/upload_file:")
            if st.button("Use the sample resume", icon=":material/description:", key="need_sample"):
                use_sample_resume()
                st.rerun()
    st.stop()


def report_picker(label: str = "Job report", key: str = "report_pick") -> dict | None:
    """Choose one saved report; the current one is selected first."""
    reports = call("GET", "/reports")
    if not reports:
        with st.container(border=True):
            st.markdown("**No job reports yet.** Match your resume with a job first.")
            st.page_link(PAGES["matcher"], label="Open Job Matcher", icon=":material/work:")
        return None
    ids = [r["id"] for r in reports]
    titles = {r["id"]: f"{r['title'][:60]} · {'–' if r['score'] is None else str(r['score']) + '%'}"
              for r in reports}
    current = st.session_state.get("report_id")
    index = ids.index(current) if current in ids else 0
    picked = st.selectbox(label, ids, index=index, format_func=titles.get, key=f"{key}_{current}")
    st.session_state.report_id = picked
    return {**call("GET", f"/reports/{picked}"), "id": picked}


# ---------------------------------------------------------------- small helpers
def short_role(title: str) -> str:
    """ "Python Developer - Example Ltd (Bengaluru)" -> "Python Developer" """
    return re.split(r"\s+[-–|@]\s+|\s+at\s+|\s*\(", title or "")[0].strip()[:120]


def sample_jobs() -> list[dict]:
    return json.loads((DATA / "sample_jobs.json").read_text(encoding="utf-8"))


def pct(value) -> str:
    return "–" if value is None else f"{value}%"


def score_ring(score: int | None, out_of: int, caption: str, alt: str, height: int = 210):
    """A ring that fills to the score, with the number in the middle."""
    value = score or 0
    st.echarts_chart({
        "series": [{
            "type": "gauge", "startAngle": 90, "endAngle": -270, "min": 0, "max": out_of,
            "progress": {"show": True, "roundCap": True, "width": 14},
            "pointer": {"show": False}, "axisTick": {"show": False}, "splitLine": {"show": False},
            "axisLabel": {"show": False}, "axisLine": {"lineStyle": {"width": 14}},
            "title": {"show": True, "offsetCenter": [0, "38%"], "fontSize": 12},
            "detail": {"valueAnimation": True, "offsetCenter": [0, "-6%"], "fontSize": 34,
                       "fontWeight": "bold", "formatter": "{value}"},
            "data": [{"value": value, "name": caption}],
        }],
    }, height=height, alt=alt)


@st.cache_data(ttl=3600, show_spinner=False)
def learning_plan(skill: str, report_id: int | None) -> dict:
    params = {"skill": skill, **({"report_id": report_id} if report_id else {})}
    return httpx.get(API + "/learning-plan", params=params, timeout=30).json()


def show_plan(skill: str, report_id: int | None):
    plan = learning_plan(skill, report_id)
    st.markdown(f"**Project:** {plan['project']}")
    st.table({d["days"]: f"**{d['task']}.** {d['detail']}" for d in plan["days"]}, border="horizontal")


def prep_pack_button(report_id: int, key: str):
    """The PDF is made only when the button is pressed."""
    st.download_button("Interview prep pack", lambda: httpx.get(f"{API}/reports/{report_id}/prep-pack.pdf",
                                                                timeout=120).content,
                       file_name="interview_prep.pdf", mime="application/pdf",
                       icon=":material/picture_as_pdf:", key=key)


# ---------------------------------------------------------------- report pieces
def job_details(job: dict):
    rows = {label: job[key]["value"] for key, label in JOB_FIELDS.items() if key in job}
    if rows:
        st.table(rows, border="horizontal", width="content")
    else:
        st.caption("No experience, salary, location or notice period was found in this job post.")
    for check in job.get("checks", []):
        if check["ok"] is True:
            st.success(check["text"], icon=":material/check_circle:")
        elif check["ok"] is False:
            st.warning(check["text"], icon=":material/error:")
        else:
            st.info(check["text"], icon=":material/info:")


def add_to_tracker(report: dict):
    rid = report["id"]
    with st.popover("Add to job tracker", icon=":material/playlist_add:"):
        with st.form(f"track{rid}", border=False):
            company = st.text_input("Company", key=f"track_company{rid}")
            role = st.text_input("Role", value=short_role(report.get("title", "")), key=f"track_role{rid}")
            status = st.selectbox("Status", STATUSES, index=1, key=f"track_status{rid}")
            applied_on = st.date_input("Applied on", value=date.today(), key=f"track_date{rid}")
            notes = st.text_area("Notes", placeholder="Referral, recruiter name, next step...",
                                 key=f"track_notes{rid}")
            if st.form_submit_button("Add", type="primary", key=f"track_add{rid}"):
                if not company.strip() or not role.strip():
                    st.warning("Please add the company and the role.")
                else:
                    call("POST", "/applications", json={
                        "company": company.strip(), "role": role.strip(), "status": status,
                        "applied_on": applied_on.isoformat() if applied_on else None,
                        "report_id": rid, "notes": notes})
                    st.success("Added. See it in Job Tracker.")


def recheck(report: dict):
    rid = report["id"]
    with st.popover("Re-check with updated resume", icon=":material/refresh:"):
        st.caption("Upload your new resume to see if your score for this same job went up.")
        new = st.file_uploader("Updated resume", type=["pdf", "docx", "txt"], key=f"recheck_file{rid}")
        if st.button("Re-check", type="primary", key=f"recheck{rid}", disabled=new is None):
            with st.spinner("Checking..."):
                fresh = call("POST", f"/reports/{rid}/recheck", files={"resume": (new.name, new.getvalue())})
            st.session_state[f"before_{fresh['id']}"] = report["score"]
            st.session_state.report_id = fresh["id"]
            st.rerun()


def cover_letter(report: dict):
    rid = report["id"]
    with st.form(f"letter{rid}"):
        left, middle, right = st.columns(3)
        name = left.text_input("Your name", key=f"letter_name{rid}")
        company = middle.text_input("Company", key=f"letter_company{rid}")
        role = right.text_input("Role", value=short_role(report.get("title", "")), key=f"letter_role{rid}")
        submitted = st.form_submit_button("Write cover letter", type="primary", key=f"letter_go{rid}")
    key = f"letter_{rid}"
    if submitted:
        if not (name.strip() and company.strip() and role.strip()):
            st.warning("Please fill in your name, the company and the role.")
        else:
            with st.spinner("Writing..."):
                st.session_state[key] = call("POST", f"/reports/{rid}/cover-letter", json={
                    "name": name.strip(), "company": company.strip(), "role": role.strip()})
            st.session_state[key + "_n"] = st.session_state.get(key + "_n", 0) + 1
    result = st.session_state.get(key)
    if not result:
        st.caption("Every point in the letter quotes a line from your resume. Nothing is made up.")
        return
    for warning in result["warnings"]:
        st.warning(warning)
    st.caption(f"Written by: {'the AI model, then checked against your resume' if result['source'] == 'LLM' else 'the template'}. "
               "Edit it below before you send it.")
    text = st.text_area("Cover letter", value=result["text"], height=400,
                        key=f"{key}_text{st.session_state[key + '_n']}")
    st.download_button("Download as text", text, file_name="cover_letter.txt", icon=":material/download:",
                       key=f"{key}_dl")
    with st.expander("Proof used from your resume"):
        for c in result["cited"]:
            how = "used in work" if c["kind"] == "used" else "listed in skills"
            st.markdown(f"**{c['skill']}** ({how}): {c['line']}")


def interview_question(q: dict, key: str):
    with st.expander(f"{q['skill']} · {q['level']} · {q['question']}"):
        answer = st.text_area("Your answer", key=f"answer{key}", height=140)
        if st.button("Score my answer", key=f"score{key}", type="primary") and answer.strip():
            r = call("POST", "/interview/score", json={"question": q["question"], "answer": answer,
                                                       "question_id": q.get("id"), "skill": q["skill"]})
            if r["score"] is not None:
                st.metric("Score", f"{r['score']}/10")
            st.write(r["feedback"])
            for point in r["covered"]:
                st.markdown(f":material/check_circle: {point}")
            for point in r["missed"]:
                st.markdown(f":material/cancel: Missed: {point}")
            st.info(f"Follow-up: {r['follow_up']}", icon=":material/forum:")
