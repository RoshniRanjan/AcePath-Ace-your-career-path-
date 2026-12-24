"""Tailored resume suggestions for one job: what to move up, mention, prove or shorten.

Every suggestion uses only what is already in the resume. Nothing new is claimed.
"""
import re

from .cover_letter import _join, best_proof
from .resume_sections import parse
from .skills import find_in_line


def short_role(title: str) -> str:
    """ "Python Developer - Example Ltd (Bengaluru)" -> "Python Developer" """
    return re.split(r"\s+[-–|@]\s+|\s+at\s+|\s*\(", title or "")[0].strip()[:120]


def _weights(report: dict) -> dict[str, float]:
    """How much each resume skill matters for this job."""
    weights: dict[str, float] = {}
    for row in report["skills"]:
        value = 1.0 if row["required"] else 0.5
        if row["status"] == "match":
            names = {row["skill"], row.get("source") or row["skill"]}
        elif row["status"] == "partial" and row.get("source"):
            names, value = {row["source"]}, value / 2       # similar skills count less
        else:
            continue
        for name in names:
            weights[name] = max(weights.get(name, 0), value)
    return weights


def _entry_score(entry: dict, weights: dict) -> tuple[float, list[str]]:
    skills = {s for line in entry["lines"] for s in find_in_line(line) if s in weights}
    return sum(weights[s] for s in skills), sorted(skills, key=lambda s: -weights[s])


def suggest(report: dict, resume_lines: list[str]) -> list[dict]:
    weights = _weights(report)
    sections = parse(resume_lines)
    out = []

    # 1. Put the most relevant job or project first in its section.
    for section in sections:
        entries = section["entries"]
        if len(entries) < 2:
            continue
        scored = [(_entry_score(e, weights), i, e) for i, e in enumerate(entries)]
        (best_score, best_skills), best_i, best = max(scored, key=lambda x: (x[0][0], -x[1]))
        if best_i > 0 and best_score > scored[0][0][0]:
            out.append({"kind": "move", "title": f"Move \"{best['title']}\" to the top of {section['heading']}",
                        "detail": f"It shows {_join(best_skills[:3])}, which this job asks for. "
                                  "Recruiters read the first entry most closely."})

    # 2. Name the top matched skills in the summary.
    top = [r["skill"] for r in report["skills"] if r["status"] == "match" and r["required"]][:3]
    summary = next((s for s in sections if s["kind"] == "summary"), None)
    role = short_role(report.get("title", "")) or "this role"
    if top and summary:
        text = " ".join(summary["lines"])
        absent = [s for s in top if s not in find_in_line(text)]
        if absent:
            out.append({"kind": "summary", "title": f"Mention {_join(absent)} in your summary",
                        "detail": "Your resume already proves them. Saying them in the first lines "
                                  "helps a recruiter who only skims."})
    elif top:
        out.append({"kind": "summary", "title": "Add a two-line summary at the top",
                    "detail": f"For example: \"Aspiring {role} with hands-on work in "
                              f"{_join(top)}, shown in the projects below.\" Edit it to sound like you."})

    # 3. Skills that are only listed need a bullet that shows them in use.
    for row in report["skills"]:
        if row["status"] == "match" and row["required"]:
            _, kind = best_proof(row["skill"], resume_lines, row["proof"])
            if kind == "listed":
                out.append({"kind": "prove", "title": f"Show where you used {row['skill']}",
                            "detail": f"{row['skill']} is only in your skills list. Add it to a bullet "
                                      "about real work, if you used it there."})

    # 4. Entries that show nothing this job needs can be shorter.
    for section in sections:
        for entry in section["entries"]:
            score, _ = _entry_score(entry, weights)
            if score == 0 and len(entry["lines"]) > 1:
                out.append({"kind": "shorten", "title": f"Shorten \"{entry['title']}\" for this job",
                            "detail": "It shows no skill this job asks for. Keep it to one line, so "
                                      "your relevant work stands out."})
    return out
