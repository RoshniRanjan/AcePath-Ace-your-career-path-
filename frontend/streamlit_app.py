"""CareerPilot AI web app. Start the backend first, then: streamlit run frontend/streamlit_app.py"""
from pathlib import Path

import streamlit as st

from ui import PAGES, call

ASSETS = Path(__file__).resolve().parent / "assets"

st.set_page_config(page_title="CareerPilot AI", page_icon=str(ASSETS / "icon.svg"), layout="wide")
st.logo(str(ASSETS / "logo.svg"), size="large", icon_image=str(ASSETS / "icon.svg"))


def page(key: str, title: str, icon: str, help: str, default: bool = False) -> st.Page:
    return st.Page(PAGES[key], title=title, icon=icon, help=help, default=default)


nav = st.navigation({
    "": [page("dashboard", "Dashboard", ":material/space_dashboard:", default=True,
              help="Your job search at a glance: resume score, job matches, applications and practice.")],
    "Resume": [
        page("analyzer", "Resume Analyzer", ":material/document_scanner:",
             "Upload your resume for a health score, an evidence check of every skill, and fixes."),
        page("optimizer", "Resume Optimizer", ":material/auto_fix_high:",
             "Tailor your resume to one job: ATS keywords, what to move up, better bullets, cover letter."),
        page("history", "Resume History", ":material/history:",
             "All saved resumes and job reports, and how your score changed over time."),
    ],
    "Jobs": [
        page("matcher", "Job Matcher", ":material/work:",
             "Match your resume with one job post, or compare up to 5 jobs to find your best fit."),
        page("gaps", "Skill Gap Analysis", ":material/insights:",
             "Skills missing across all the jobs you checked, with a one-week plan for each."),
        page("tracker", "Job Tracker", ":material/view_kanban:",
             "Track applications, see what needs action today and copy follow-up messages."),
    ],
    "Prepare": [
        page("interview", "Mock Interview", ":material/record_voice_over:",
             "Practise questions for a job or core CS topics, and get your answers scored."),
        page("assistant", "AI Career Assistant", ":material/smart_toy:",
             "Chat about your resume: explain a project, find weaknesses, practise questions."),
    ],
    "Account": [page("settings", "Settings", ":material/settings:",
                     "AI model and search status, and how to set up an AI model.")],
})

# A button on another page asked to open this one (see ui.go).
if target := st.session_state.pop("goto", None):
    st.switch_page(target)

# ---- Shared state: the resume every page works with
resumes = call("GET", "/resumes")
if "resume_id" not in st.session_state:
    st.session_state.resume_id = resumes[0]["id"] if resumes else None

with st.sidebar:
    if resumes:
        ids = [r["id"] for r in resumes]
        names = {r["id"]: f"{r['name'][:30]} · {r['score']}/100" for r in resumes}
        current = st.session_state.resume_id if st.session_state.resume_id in ids else ids[0]
        st.session_state.resume_id = st.selectbox(
            "Current resume", ids, index=ids.index(current), format_func=names.get,
            key=f"sidebar_resume_{current}", help="Every page uses this resume.")
    else:
        st.caption("No resume yet. Add one in Resume Analyzer.")

st.title(nav.title, icon=nav.icon)
nav.run()
