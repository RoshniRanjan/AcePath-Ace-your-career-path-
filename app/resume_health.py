"""Resume health check, without any job description.

Scores five areas out of 100 and runs the evidence check: for every skill on the resume,
is there a line that shows it being used, or is it only listed?
"""
import re

from . import rag
from .cover_letter import ACTION, best_proof
from .improver import BULLET, NUMBER, WEAK, weak_bullets
from .resume_sections import parse
from .skills import extract

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?:\+91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b|\+\d{1,3}[\s-]?\d{6,12}")
LINKEDIN = re.compile(r"linkedin\.com/in/|\blinkedin\b", re.I)
PROFILE = re.compile(r"github\.com/|\bgithub\b|portfolio|leetcode|kaggle", re.I)
NEEDED = {"skills": "Skills", "projects": "Projects", "education": "Education"}


def _category(name: str, points: float, out_of: int, tips: list[str]) -> dict:
    return {"name": name, "score": round(points), "max": out_of, "tips": tips}


def analyse(lines: list[str]) -> dict:
    text = "\n".join(lines)
    sections = parse(lines)
    kinds = {s["kind"] for s in sections}
    categories = []

    # 1. Contact details (10)
    found = {"Email": bool(EMAIL.search(text)), "Phone": bool(PHONE.search(text)),
             "LinkedIn": bool(LINKEDIN.search(text)), "GitHub or portfolio": bool(PROFILE.search(text))}
    names = {"Email": "email address", "Phone": "phone number", "LinkedIn": "LinkedIn profile link",
             "GitHub or portfolio": "GitHub or portfolio link"}
    tips = [f"Add your {names[k]}." for k, v in found.items() if not v]
    categories.append(_category("Contact details", 2.5 * sum(found.values()), 10, tips))

    # 2. Sections (20)
    have = {label: kind in kinds for kind, label in NEEDED.items()}
    have["Experience or internships"] = "experience" in kinds
    have["Summary"] = "summary" in kinds
    weights = {"Skills": 5, "Projects": 5, "Education": 4, "Experience or internships": 3, "Summary": 3}
    tips = [f"Add {'an' if k[0] in 'AEIOU' else 'a'} {k} section." if k != "Experience or internships" else
            "Add internships, freelance or open-source work under Experience." for k, v in have.items() if not v]
    categories.append(_category("Sections", sum(weights[k] for k, v in have.items() if v), 20, tips))

    # 3. Skills and evidence (25): the evidence engine
    skills, _ = extract(lines)
    evidence = []
    for name, info in skills.items():
        if info["via"]:
            continue                      # "SQL via MySQL" is not a separate claim
        line, kind = best_proof(name, lines, info["evidence"])
        evidence.append({"skill": name, "kind": kind, "line": line})
    proven = [e for e in evidence if e["kind"] == "used"]
    count_points = min(len(evidence), 8) / 8 * 10
    proof_points = (len(proven) / len(evidence) * 15) if evidence else 0
    tips = []
    if len(evidence) < 5:
        tips.append("Name the tools and languages you used. We found only "
                    f"{len(evidence)} technical skill{'s' if len(evidence) != 1 else ''}.")
    unproven = [e["skill"] for e in evidence if e["kind"] != "used"]
    if unproven:
        tips.append(f"{len(unproven)} skill{'s are' if len(unproven) > 1 else ' is'} only listed, with no "
                    f"line showing real use: {', '.join(unproven[:5])}.")
    categories.append(_category("Skills and evidence", count_points + proof_points, 25, tips))

    # 4. Bullet quality (30)
    bullets = [BULLET.sub("", l) for l in lines if BULLET.match(l)]
    if bullets:
        action = sum(b.lower().startswith(ACTION) for b in bullets) / len(bullets)
        numbers = sum(bool(NUMBER.search(b)) for b in bullets) / len(bullets)
        weak = sum(bool(WEAK.search(b)) for b in bullets) / len(bullets)
        points = 12 * action + 12 * numbers + 6 * (1 - weak)
        tips = []
        if action < 0.7:
            tips.append(f"Only {action:.0%} of bullets start with an action verb such as Built or Designed.")
        if numbers < 0.5:
            tips.append(f"Only {numbers:.0%} of bullets have a number. Add users, accuracy, time saved "
                        "or data size, where you can prove it.")
        if weak:
            tips.append("Replace weak phrases like 'worked on', 'helped' and 'responsible for'.")
    else:
        points, tips = 0, ["Write your experience and projects as bullet points starting with - or •."]
    categories.append(_category("Bullet quality", points, 30, tips))

    # 5. Length (15): about one page for students and early-career roles
    words = len(text.split())
    if 300 <= words <= 800:
        points, tips = 15, []
    elif words < 300:
        points, tips = 15 * words / 300, [f"{words} words is short. Aim for 300 to 800 (about one page)."]
    else:
        points, tips = max(0, 15 - (words - 800) / 60), [f"{words} words is long. Aim for one page."]
    categories.append(_category("Length", points, 15, tips))

    weak = weak_bullets(lines, limit=8)
    for b in weak:
        b["tip"] = rag.find_tips(" ".join(b["reasons"]) + " " + b["original"], k=1)[0]
    return {
        "score": sum(c["score"] for c in categories), "categories": categories,
        "contact": found, "sections": have, "words": words, "evidence": evidence, "bullets": weak,
    }
