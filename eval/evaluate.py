"""Measure accuracy against hand-labelled answers. Run: python -m eval.evaluate

Baseline = plain word search for each skill's name. Our score must beat it.
"""
import json
import re
from pathlib import Path

from app import matcher, skills

PAIRS = json.loads((Path(__file__).parent / "labelled_pairs.json").read_text(encoding="utf-8"))


def ours(pair: dict) -> tuple[set, set]:
    jd, _ = skills.extract(pair["jd"].splitlines(), is_jd=True)
    resume, _ = skills.extract(pair["resume"].splitlines())
    rows = matcher.match(jd, resume)["skills"]
    return set(jd), {r["skill"] for r in rows if r["status"] == "missing"}


def baseline(pair: dict) -> tuple[set, set]:
    def words(text):
        return {s for s in skills.TAXONOMY if re.search(rf"(?<!\w){re.escape(s)}(?!\w)", text, re.I)}
    jd = words(pair["jd"])
    return jd, jd - words(pair["resume"])


def scores(results: list[tuple[set, set]]) -> tuple[float, float, float]:
    tp = sum(len(got & want) for got, want in results)
    got_n = sum(len(got) for got, _ in results)
    want_n = sum(len(want) for _, want in results)
    p, r = tp / got_n if got_n else 0, tp / want_n
    return p, r, 2 * p * r / (p + r) if p + r else 0


if __name__ == "__main__":
    print(f"{len(PAIRS)} labelled pairs\n{'':28}Precision  Recall  F1")
    for label, method in (("Baseline", baseline), ("This project", ours)):
        output = [method(p) for p in PAIRS]
        for i, (task, field) in enumerate((("JD skills", "jd_skills"), ("skill gaps", "missing"))):
            p, r, f = scores([(o[i], set(pair[field])) for o, pair in zip(output, PAIRS)])
            print(f"{label + ': ' + task:28}{p:8.0%}{r:8.0%}{f:6.0%}")
    print("\nMistakes to fix next:")
    for pair in PAIRS:
        for i, field in enumerate(("jd_skills", "missing")):
            got, want = ours(pair)[i], set(pair[field])
            if got != want:
                print(f"  Pair {pair['id']} {field}: extra={sorted(got - want)} not found={sorted(want - got)}")
