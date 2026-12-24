"""Compare one resume with several job descriptions and pick the best fit."""
from collections import Counter


def summarise(title: str, report: dict) -> dict:
    rows = report["skills"]
    return {
        "report_id": report.get("id"), "title": title, "score": report["score"],
        "matched": sum(r["status"] == "match" for r in rows),
        "similar": sum(r["status"] == "partial" for r in rows),
        "missing_required": [r["skill"] for r in rows if r["status"] == "missing" and r["required"]],
        "missing_optional": [r["skill"] for r in rows if r["status"] == "missing" and not r["required"]],
    }


def rank(jobs: list[dict]) -> dict:
    """Highest score first. On a tie, the job with fewer missing required skills wins."""
    ranked = sorted(jobs, key=lambda j: (-(j["score"] or 0), len(j["missing_required"])))
    counts = Counter(s for j in jobs for s in j["missing_required"] + j["missing_optional"])
    common = [{"skill": s, "jobs": n} for s, n in counts.most_common() if n >= 2]
    return {"jobs": ranked, "best": ranked[0]["title"] if ranked else None, "common_gaps": common}
