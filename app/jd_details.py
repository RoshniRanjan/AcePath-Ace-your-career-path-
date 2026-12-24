"""Job details from Indian job posts (Naukri, LinkedIn India, Instahire style).

Reads the facts that sit around the skills: experience in years, salary in LPA,
notice period, location, work mode and degree. Each value keeps the line it came from.
"""
import re

RANGE = r"(\d{1,2}(?:\.\d)?)\s*(?:-|–|to)\s*(\d{1,2}(?:\.\d)?)"
EXPERIENCE = re.compile(RANGE + r"\s*(?:\+\s*)?(?:yrs?|years?)\b", re.I)
MIN_EXPERIENCE = re.compile(r"(\d{1,2})\s*\+\s*(?:yrs?|years?)\b"
                            r"|(?:minimum|min\.?|at least)\s*(\d{1,2})\s*(?:yrs?|years?)\b", re.I)
FRESHER = re.compile(r"\bfreshers?\b|\b(?:20\d\d|recent)\s+(?:graduates?|pass[- ]?outs?|batch)\b", re.I)
SALARY = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:-|–|to)\s*(\d{1,3}(?:\.\d{1,2})?)"
                    r"\s*(?:lpa|lakhs?|lacs?|l\.p\.a)\b", re.I)
SALARY_HIDDEN = re.compile(r"\b(?:salary|ctc|package)\b.{0,20}\bnot disclosed\b", re.I)
NOTICE = re.compile(r"notice\s*period\s*[:\-]?\s*([^.;|]{1,40})|\b(immediate joiners?)\b", re.I)
LABELLED_LOCATION = re.compile(r"^\s*(?:job\s+)?locations?\s*[:\-]\s*(.+)$", re.I)
WORK_MODE = re.compile(r"\b(remote|work from home|wfh|hybrid|work from office|wfo|on-?site)\b", re.I)

CITIES = ["Bengaluru", "Bangalore", "Hyderabad", "Pune", "Chennai", "Mumbai", "Navi Mumbai", "Delhi",
          "New Delhi", "Delhi NCR", "Gurugram", "Gurgaon", "Noida", "Kolkata", "Ahmedabad", "Kochi",
          "Jaipur", "Indore", "Chandigarh", "Coimbatore", "Thiruvananthapuram", "Bhubaneswar",
          "Mysuru", "Nagpur", "Vadodara", "Visakhapatnam", "Lucknow"]
CITY = re.compile(r"\b(" + "|".join(sorted(map(re.escape, CITIES), key=len, reverse=True)) + r")\b", re.I)

# Short names a recruiter writes, mapped to one name each.
DEGREES = {
    "B.Tech / B.E.": r"b\.?\s?tech|\bb\.e\b",     # needs the dot, so the word "be" is not a degree
    "M.Tech / M.E.": r"m\.?\s?tech|\bm\.?e\b\.",
    "BCA": r"\bbca\b", "MCA": r"\bmca\b",
    "B.Sc": r"\bb\.?\s?sc\b", "M.Sc": r"\bm\.?\s?sc\b",
    "MBA": r"\bmba\b|\bpgdm\b", "Any graduate": r"\bany\s+(?:graduate|graduation)\b",
}
DEGREE = {name: re.compile(pattern, re.I) for name, pattern in DEGREES.items()}
# A master's degree also meets the matching bachelor's requirement.
HIGHER = {"M.Tech / M.E.": ["B.Tech / B.E."], "MCA": ["BCA", "B.Sc"], "M.Sc": ["B.Sc"]}


def _first(lines: list[str], pattern: re.Pattern) -> tuple[re.Match, str] | tuple[None, None]:
    for line in lines:
        hit = pattern.search(line)
        if hit:
            return hit, line
    return None, None


def degrees_in(lines: list[str]) -> list[str]:
    text = "\n".join(lines)
    return [name for name, pattern in DEGREE.items() if pattern.search(text)]


def extract(jd_lines: list[str], resume_lines: list[str] | None = None) -> dict:
    """Return {"field": {"value": ..., "line": ...}} for each field found, plus "checks"."""
    found: dict = {}

    hit, line = _first(jd_lines, EXPERIENCE)
    if hit:
        low, high = float(hit.group(1)), float(hit.group(2))
        found["experience"] = {"value": f"{hit.group(1)}–{hit.group(2)} years", "line": line,
                               "min": low, "max": high}
    else:
        hit, line = _first(jd_lines, MIN_EXPERIENCE)
        if hit:
            years = float(hit.group(1) or hit.group(2))
            found["experience"] = {"value": f"{years:g}+ years", "line": line, "min": years, "max": None}
    hit, line = _first(jd_lines, FRESHER)
    if hit:
        found["freshers"] = {"value": "Freshers can apply", "line": line}

    hit, line = _first(jd_lines, SALARY)
    if hit:
        found["salary"] = {"value": f"₹{hit.group(1)}–{hit.group(2)} LPA", "line": line}
    else:
        hit, line = _first(jd_lines, SALARY_HIDDEN)
        if hit:
            found["salary"] = {"value": "Not disclosed", "line": line}

    hit, line = _first(jd_lines, NOTICE)
    if hit:
        value = (hit.group(1) or hit.group(2)).strip(" :-")
        found["notice"] = {"value": value[:1].upper() + value[1:], "line": line}

    hit, line = _first(jd_lines, LABELLED_LOCATION)
    if hit:
        found["location"] = {"value": hit.group(1).strip()[:80], "line": line}
    else:
        cities = list(dict.fromkeys(m.group(1).title() for l in jd_lines for m in CITY.finditer(l)))
        if cities:
            found["location"] = {"value": ", ".join(cities[:4]), "line": None}

    hit, line = _first(jd_lines, WORK_MODE)
    if hit:
        mode = hit.group(1).lower()
        mode = {"wfh": "Remote", "work from home": "Remote", "wfo": "Work from office",
                "onsite": "Work from office", "on-site": "Work from office"}.get(mode, mode.capitalize())
        found["work_mode"] = {"value": mode, "line": line}

    wanted = degrees_in(jd_lines)
    if wanted:
        found["education"] = {"value": ", ".join(wanted), "line": None}

    found["checks"] = _checks(found, wanted, resume_lines or [])
    return found


def _checks(found: dict, wanted: list[str], resume_lines: list[str]) -> list[dict]:
    """Simple yes/no checks a recruiter's filter would run before reading the resume."""
    checks = []
    if wanted and resume_lines:
        have = degrees_in(resume_lines)
        covered = set(have) | {ug for pg in have for ug in HIGHER.get(pg, ())}
        ok = "Any graduate" in wanted or bool(covered & set(wanted))
        checks.append({"ok": ok, "text": (
            f"Degree: the job asks for {' or '.join(wanted)}. Your resume shows "
            f"{', '.join(have) if have else 'no degree we could read'}")})
    exp = found.get("experience")
    if exp and exp["min"] >= 2 and "freshers" not in found:
        checks.append({"ok": None, "text": (
            f"Experience: the job asks for at least {exp['min']:g} years. Many portals filter by "
            "this, so apply only if your internships and jobs add up to it.")})
    return checks
