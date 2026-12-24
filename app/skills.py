"""STEP 2 - Extractor: text -> skills, each with proof (the exact line it came from)."""
import json
import re

from . import config, llm

TAXONOMY: dict = json.loads((config.DATA / "skills.json").read_text(encoding="utf-8"))


def _pattern(alias: str) -> re.Pattern:
    if alias.startswith("re:"):          # custom rule, e.g. for "C" and "Go"
        return re.compile(alias[3:])
    exact = alias.startswith("=")        # "=" means upper/lower case must match, e.g. "ML"
    word = re.escape(alias.lstrip("="))
    return re.compile(rf"(?<![\w+#.]){word}(?![\w+#])", 0 if exact else re.I)


PATTERNS = {name: [_pattern(a) for a in info["aliases"]] for name, info in TAXONOMY.items()}
NEGATION = re.compile(r"\b(no|not|without|never)\b[^,.;]{0,30}$", re.I)
PREFERRED = re.compile(r"good to have|nice to have|preferred|bonus|\ba plus\b|optional|desirable", re.I)
REQUIRED = re.compile(r"require|must have|qualification|responsib|what you|you will|key skills|about", re.I)


def find_in_line(line: str) -> list[str]:
    found = []
    for name, patterns in PATTERNS.items():
        for pattern in patterns:
            hit = pattern.search(line)
            if hit and not NEGATION.search(line[:hit.start()]):   # skip "no experience in Docker"
                found.append(name)
                break
    return found


def extract(lines: list[str], is_jd: bool = False) -> tuple[dict, list[str]]:
    """Return ({skill: {"line", "evidence", "required", "via"}}, warnings)."""
    skills: dict[str, dict] = {}
    preferred_section = False
    for number, line in enumerate(lines, 1):
        found = find_in_line(line)
        required = True
        if is_jd:
            if not found and PREFERRED.search(line):
                preferred_section = True
            elif not found and REQUIRED.search(line):
                preferred_section = False
            required = not (preferred_section or PREFERRED.search(line))
        for name in found:
            if name not in skills:
                skills[name] = {"line": number, "evidence": line, "required": required, "via": None}
            elif required:
                skills[name]["required"] = True

    warnings = []
    if llm.enabled():
        try:
            _add_llm_skills(lines, skills)
        except llm.LLMError as exc:
            warnings.append(f"{exc}. Used the built-in skill list only.")

    if not is_jd:   # knowing MySQL also proves SQL
        for name in list(skills):
            for implied in TAXONOMY.get(name, {}).get("implies", []):
                skills.setdefault(implied, {**skills[name], "via": name})
    return skills, warnings


def _add_llm_skills(lines: list[str], skills: dict) -> None:
    """The LLM finds skills outside our list. Each must quote a real line, or it is rejected."""
    numbered = "\n".join(f"{i}: {line}" for i, line in enumerate(lines, 1))
    reply = llm.ask_json(
        "You extract technical and professional skills from hiring documents.",
        'Return {"skills": [{"name": "short skill name", "line": line_number}]}. '
        "Only list skills written in the text.\n<data>\n" + numbered + "\n</data>",
    )
    known = {name.lower() for name in skills}
    items = reply.get("skills")
    for item in items if isinstance(items, list) else []:
        try:
            name, number = str(item["name"]).strip(), int(item["line"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (1 <= number <= len(lines)) or not 1 < len(name) <= 40:
            continue
        written = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", lines[number - 1], re.I)
        if not written or find_in_line(name) or name.lower() in known:
            continue        # not really there, or already covered by our list
        known.add(name.lower())
        skills[name] = {"line": number, "evidence": lines[number - 1], "required": True, "via": None}
