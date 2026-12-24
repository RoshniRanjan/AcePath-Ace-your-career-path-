"""STEPS 3 and 4 - Matcher and gap finder: compare JD skills with resume skills."""
from . import embeddings
from .skills import TAXONOMY

POINTS = {"match": 1.0, "partial": 0.5, "missing": 0.0}


def _related(jd_skill: str, resume: dict) -> str | None:
    """Find a similar skill, e.g. the JD wants FastAPI and the resume has Flask."""
    family = TAXONOMY.get(jd_skill, {}).get("family")
    if family:
        for name in resume:
            if TAXONOMY.get(name, {}).get("family") == family:
                return name
    # For skills outside our list, compare meaning (needs the real embedding model).
    if jd_skill not in TAXONOMY and resume and embeddings.semantic():
        best = max(resume, key=lambda name: embeddings.similarity(jd_skill, name))
        if embeddings.similarity(jd_skill, best) >= 0.80:
            return best
    return None


def match(jd: dict, resume: dict) -> dict:
    lookup = {name.lower(): name for name in resume}
    rows = []
    for skill, info in jd.items():
        row = {"skill": skill, "required": info["required"], "jd_line": info["evidence"],
               "status": "missing", "proof": None, "proof_line": None, "note": "", "source": None}
        source = lookup.get(skill.lower())
        if source:
            row["status"] = "match"
            if resume[source]["via"]:
                row["note"] = f"Shown through {resume[source]['via']}"
        else:
            source = _related(skill, resume)
            if source:
                row["status"] = "partial"
                row["note"] = f"You know {source}, which is similar"
        if source:
            row["proof"], row["proof_line"] = resume[source]["evidence"], resume[source]["line"]
            row["source"] = resume[source]["via"] or source    # the resume skill that proves it
        rows.append(row)

    # Required skills count fully, "good to have" skills count half.
    weight = lambda r: 1.0 if r["required"] else 0.5
    total = sum(weight(r) for r in rows)
    earned = sum(weight(r) * POINTS[r["status"]] for r in rows)
    order = {"missing": 0, "partial": 1, "match": 2}
    rows.sort(key=lambda r: (order[r["status"]], not r["required"]))
    return {"score": round(100 * earned / total) if total else None, "skills": rows}
