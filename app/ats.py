"""ATS keyword check: does the resume use the exact words of the job post?

The skill matcher is generous: it knows MySQL proves SQL and Flask is close to FastAPI.
Many applicant tracking systems are not. They search for the words the recruiter typed.
This check finds those words and reports which ones the resume does not contain as written.
"""
import re
from collections import Counter

from .skills import PATTERNS

STOP = set("""a an and are as at be by can do for from has have in into is it its of on or our
should the their this to we will with you your who what when where which while within able also
any all about across more most other such using use used work working team teams strong good
great excellent knowledge understanding experience experienced years year skills skill ability
candidate candidates role roles job jobs company description requirements required preferred
must nice plus bonus responsibilities responsible including include etc well new based day
days like least minimum hands per one two three part full time looking join help build
building develop developing developer development""".split())
WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#.\-]*[A-Za-z0-9+#]|[A-Za-z]")


def _has(text: str, phrase: str) -> bool:
    """Exact phrase, any case, whole words, plural allowed ("API" finds "APIs")."""
    return re.search(rf"(?<![\w+#]){re.escape(phrase)}(?:e?s)?(?![\w+#])", text, re.I) is not None


def _written_as(skill: str, lines: list[str]) -> str | None:
    """How a skill is written in these lines, e.g. "Node.js" or "NodeJS"."""
    for line in lines:
        for pattern in PATTERNS.get(skill, []):
            hit = pattern.search(line)
            if hit:
                return hit.group(0)
    for line in lines:      # skills the LLM found are written as their own name
        if _has(line, skill):
            return skill
    return None


def check(report: dict, jd_lines: list[str], resume_lines: list[str], extra: int = 8) -> dict:
    resume_text = "\n".join(resume_lines)
    items = []
    for row in report["skills"]:
        word = _written_as(row["skill"], jd_lines) or row["skill"]
        found = _has(resume_text, word)
        note = ""
        if not found and row["status"] == "partial":
            note = (f"You know {row.get('source') or 'a similar skill'}, not {word}. "
                    f"Add \"{word}\" only after you have used it.")
        elif not found and row["status"] == "match":
            yours = _written_as(row.get("source") or row["skill"], resume_lines)
            note = (f"Your resume says \"{yours}\". Also write \"{word}\" exactly as the job post does."
                    if yours else f"Write \"{word}\" exactly as the job post does.")
        elif not found:
            note = "Missing skill. Add it only if you have really used it."
        items.append({"keyword": word, "kind": "skill", "required": row["required"],
                      "found": found, "note": note})

    # Other words the post repeats, such as "backend" or "deployment".
    taken = {i["keyword"].lower() for i in items}
    counts = Counter(w.lower() for line in jd_lines for w in WORD.findall(line))
    for word, n in counts.most_common():
        if len([i for i in items if i["kind"] == "term"]) >= extra or n < 2:
            break
        if word in STOP or word in taken or len(word) < 3 or word.isdigit():
            continue
        if any(word in t.lower().split() for t in taken):
            continue
        found = _has(resume_text, word)
        items.append({"keyword": word, "kind": "term", "required": False, "found": found,
                      "note": "" if found else f"The post uses \"{word}\" {n} times."})

    weight = lambda i: 2 if i["kind"] == "skill" and i["required"] else 1
    total = sum(weight(i) for i in items)
    score = round(100 * sum(weight(i) for i in items if i["found"]) / total) if total else None
    items.sort(key=lambda i: (i["found"], i["kind"] != "skill", not i["required"]))
    return {"score": score, "keywords": items}
