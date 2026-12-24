"""A one-week learning plan for a missing skill, built around a project you already have."""
import json

from . import config, rag
from .resume_sections import project_titles

PLANS: dict = json.loads((config.DATA / "learning_plans.json").read_text(encoding="utf-8"))


def plan(skill: str, resume_lines: list[str] | None = None) -> dict:
    info = PLANS.get(skill)
    projects = project_titles(resume_lines or [])
    if info and projects and "{project}" in info.get("extend", ""):
        build = info["extend"].format(project=f"your \"{projects[0]}\" project")
    elif info:
        build = info["project"]
    else:
        build = f"Build one small project that uses {skill}, end to end, and keep it simple."
    basics = info["basics"] if info else f"The official {skill} getting-started guide, end to end."
    has_questions = any(q["skill"] == skill for q in rag.QUESTIONS.values())
    practice = (f"Answer the {skill} questions in this app's mock interview, then explain your "
                "project out loud in 2 minutes." if has_questions else
                "Explain your project out loud in 2 minutes: the problem, what you built and one thing "
                "that went wrong.")
    return {"skill": skill, "project": build, "days": [
        {"days": "Day 1–2", "task": "Learn the basics", "detail": basics},
        {"days": "Day 3–5", "task": "Build", "detail": build},
        {"days": "Day 6", "task": "Show it", "detail": "Push it to GitHub with a README and a screenshot. "
                                                       "Add one resume bullet with a real result."},
        {"days": "Day 7", "task": "Practise", "detail": practice},
    ]}
