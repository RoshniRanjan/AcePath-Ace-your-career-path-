"""Cover letter draft that cites proof from the resume.

Every claim in the letter points to a resume line. An LLM may polish the wording, but its
version is thrown away if it names a skill or a number that the resume does not have.
"""
from . import llm
from .improver import BULLET, NUMBER, WEAK
from .skills import TAXONOMY, find_in_line

ACTION = ("built", "designed", "developed", "created", "trained", "led", "automated", "deployed",
          "implemented", "wrote", "tested", "improved", "reduced", "migrated", "analysed", "analyzed")


def _names_for(skill: str) -> set[str]:
    """The skill itself, plus skills that prove it (MySQL proves SQL)."""
    return {skill} | {name for name, info in TAXONOMY.items() if skill in info.get("implies", [])}


def _is_skill_list(line: str) -> bool:
    """True for lines like "Languages: Python, Java, SQL" that name skills but show no work."""
    found = find_in_line(line)
    separators = line.count(",") + line.count("|") + line.count("•")
    return len(found) >= 2 and separators >= 2 and len(line.split()) <= 2 * len(found) + 1


def best_proof(skill: str, lines: list[str], fallback: str | None = None) -> tuple[str | None, str]:
    """Pick the resume line that best shows the skill in use.

    Returns (line, kind). kind is "used" for a sentence about real work, "listed" when the
    skill only appears in a list of skills, and "none" when it is not found.
    """
    names, best, best_points = _names_for(skill), None, -99
    for line in lines:
        if not names & set(find_in_line(line)):
            continue
        text = BULLET.sub("", line)
        points = 0
        points += 2 if BULLET.match(line) or text.lower().startswith(ACTION) else 0
        points += 2 if NUMBER.search(text) else 0
        points -= 1 if WEAK.search(text) else 0
        points -= 5 if _is_skill_list(text) else 0
        if points > best_points:
            best, best_points = text, points
    if best is None and fallback:
        best = BULLET.sub("", fallback)
    if best is None:
        return None, "none"
    return best, "listed" if _is_skill_list(best) else "used"


def cite(report: dict, limit: int = 4) -> list[dict]:
    """Choose which matched skills the letter talks about, required skills first."""
    lines = report.get("resume_lines") or []
    cited = []
    for row in sorted(report["skills"], key=lambda r: not r["required"]):
        if row["status"] != "match":
            continue
        line, kind = best_proof(row["skill"], lines, row["proof"])
        if line:
            cited.append({"skill": row["skill"], "line": line, "kind": kind})
    used = [c for c in cited if c["kind"] == "used"]
    listed = [c for c in cited if c["kind"] == "listed"]
    # Skills proved by the same line become one point, e.g. "React, Node.js and MongoDB".
    by_line: dict[str, dict] = {}
    for c in used:
        if c["line"] in by_line:
            by_line[c["line"]]["skills"].append(c["skill"])
        else:
            by_line[c["line"]] = {**c, "skills": [c["skill"]]}
    merged = [{**c, "skill": _join(c.pop("skills"))} for c in by_line.values()]
    return merged[:limit] + listed[:3]


def template(report: dict, name: str, company: str, role: str) -> tuple[str, list[dict]]:
    cited = cite(report)
    used = [c for c in cited if c["kind"] == "used"]
    listed = [c["skill"] for c in cited if c["kind"] == "listed"]
    partial = [r for r in report["skills"] if r["status"] == "partial"][:2]

    parts = ["Dear Hiring Manager,",
             f"I am applying for the {role} role at {company}. I read the job description carefully, "
             "and below I have linked what it asks for to work I have already done."]
    if used:
        bullets = "\n".join(f"- {c['skill']}: {c['line'].rstrip('.')}." for c in used)
        parts.append("From my experience:\n" + bullets)
    if listed:
        parts.append(f"My skills also include {_join(listed)}.")
    for r in partial:
        similar = r["note"].removeprefix("You know ").removesuffix(", which is similar")
        parts.append(f"You mention {r['skill']}. I have not used it yet, but I have worked with "
                     f"{similar}, which is close, and I am ready to learn it quickly.")
    parts.append(f"I would welcome the chance to talk about how I can contribute to {company}. "
                 "Thank you for your time.")
    parts.append(f"Yours sincerely,\n{name}")
    return "\n\n".join(parts), cited


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def is_honest(letter: str, report: dict, allowed_lines: list[str]) -> bool:
    """No skill or number in the letter may be missing from the resume."""
    source = allowed_lines + [r["skill"] for r in report["skills"] if r["status"] != "missing"]
    known_skills = {s for line in source for s in find_in_line(line)}
    known_skills |= {r["skill"] for r in report["skills"] if r["status"] != "missing"}
    known_numbers = {n for line in allowed_lines for n in NUMBER.findall(line)}
    letter_skills = set()
    for line in letter.splitlines():
        letter_skills |= set(find_in_line(line))
    return letter_skills <= known_skills and set(NUMBER.findall(letter)) <= known_numbers


def write(report: dict, name: str, company: str, role: str) -> dict:
    draft, cited = template(report, name, company, role)
    result = {"text": draft, "cited": cited, "source": "template", "warnings": []}
    if not llm.enabled():
        return result
    try:
        reply = llm.ask_json(
            "You edit cover letters for job seekers in India. Keep it under 250 words, warm and "
            "plain. Use only the facts in the draft. Never add a skill, tool, number, company or "
            "achievement that is not in the draft. Keep the sign-off name.",
            'Return {"letter": "..."}\n<data>\n' + draft + "\n</data>")
        text = str(reply.get("letter", "")).strip()
    except llm.LLMError as exc:
        result["warnings"].append(f"{exc}. Showing the template letter.")
        return result
    if text and is_honest(text, report, draft.splitlines()):
        result.update(text=text, source="LLM")
    elif text:
        result["warnings"].append("The LLM version added a skill or number that is not in your "
                                  "resume, so it was rejected. Showing the template letter.")
    return result
