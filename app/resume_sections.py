"""Split resume lines into sections (SKILLS, PROJECTS...) and entries (one job or project each).

A section starts at a short heading such as "PROJECTS" or "Work Experience". Inside
EXPERIENCE and PROJECTS, a line that is not a bullet starts a new entry, and the bullets
under it belong to that entry.
"""
import re

from .improver import BULLET

KNOWN = {
    "summary": "summary", "profile": "summary", "objective": "summary", "about me": "summary",
    "professional summary": "summary", "career objective": "summary",
    "skills": "skills", "technical skills": "skills", "key skills": "skills", "tech stack": "skills",
    "experience": "experience", "work experience": "experience", "professional experience": "experience",
    "internships": "experience", "internship": "experience", "employment": "experience",
    "projects": "projects", "academic projects": "projects", "personal projects": "projects",
    "education": "education", "certifications": "other", "achievements": "other",
    "awards": "other", "extracurricular activities": "other", "publications": "other",
}
ENTRY_SECTIONS = ("experience", "projects")


def heading_kind(line: str) -> str | None:
    """Return the section kind if this line is a heading, else None."""
    text = line.strip().rstrip(":").strip()
    if not text or BULLET.match(line) or len(text.split()) > 4:
        return None
    kind = KNOWN.get(text.lower())
    if kind:
        return kind
    if text.isupper() and re.fullmatch(r"[A-Z &/]+", text):
        return "other"
    return None


def parse(lines: list[str]) -> list[dict]:
    """Return [{"kind", "heading", "line", "lines": [...], "entries": [...]}].

    Each entry is {"title", "line", "lines": [title and its bullets]}. Line numbers start at 1.
    """
    sections = [{"kind": "top", "heading": None, "line": 0, "lines": [], "entries": []}]
    for number, line in enumerate(lines, 1):
        kind = heading_kind(line)
        if kind:
            sections.append({"kind": kind, "heading": line.strip().rstrip(":"), "line": number,
                             "lines": [], "entries": []})
            continue
        section = sections[-1]
        section["lines"].append(line)
        if section["kind"] not in ENTRY_SECTIONS:
            continue
        if not BULLET.match(line) or not section["entries"]:
            section["entries"].append({"title": BULLET.sub("", line), "line": number, "lines": []})
        section["entries"][-1]["lines"].append(line)
    return [s for s in sections if s["lines"] or s["kind"] != "top"]


def project_titles(lines: list[str]) -> list[str]:
    return [e["title"] for s in parse(lines) if s["kind"] == "projects" for e in s["entries"]]
