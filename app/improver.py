"""STEP 5 - Improver: find weak resume bullets and suggest better wording.

Safety rule: a rewrite may never add a skill or a number that was not in the original.
"""
import re

from . import llm, rag
from .skills import find_in_line

WEAK = re.compile(r"\b(worked on|helped|responsible for|involved in|assisted|participated|"
                  r"was part of|did|handled)\b", re.I)
BULLET = re.compile(r"^\s*[-•*▪●–]\s*")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def weak_bullets(lines: list[str], limit: int = 5) -> list[dict]:
    found = []
    for number, line in enumerate(lines, 1):
        text = BULLET.sub("", line)
        weak = WEAK.search(text)
        if not weak and not BULLET.match(line):
            continue
        reasons = []
        if weak:
            reasons.append(f"Weak wording: '{weak.group(0)}'")
        if not NUMBER.search(text):
            reasons.append("No number or result")
        if not find_in_line(text):
            reasons.append("No technology named")
        if reasons:
            found.append({"line": number, "original": text, "reasons": reasons,
                          "tip": None, "rewrite": None})
    found.sort(key=lambda b: -len(b["reasons"]))
    return found[:limit]


def is_honest(original: str, rewrite: str) -> bool:
    new_skills = set(find_in_line(rewrite)) - set(find_in_line(original))
    new_numbers = set(NUMBER.findall(rewrite)) - set(NUMBER.findall(original))
    return not new_skills and not new_numbers


def improve(lines: list[str]) -> tuple[list[dict], list[str]]:
    bullets, warnings = weak_bullets(lines), []
    for b in bullets:
        b["tip"] = rag.find_tips(" ".join(b["reasons"]) + " " + b["original"], k=1)[0]
    if bullets and llm.enabled():
        listing = "\n".join(f"{i}: {b['original']} (tip: {b['tip']})" for i, b in enumerate(bullets))
        try:
            reply = llm.ask_json(
                "You improve resume bullets. Keep every fact the same. Never add a technology, "
                "number or achievement that is not in the original.",
                'Return {"rewrites": [{"index": 0, "text": "..."}]}\n<data>\n' + listing + "\n</data>")
            items = reply.get("rewrites")
            for item in items if isinstance(items, list) else []:
                try:
                    bullet, text = bullets[int(item["index"])], str(item["text"]).strip()
                except (KeyError, TypeError, ValueError, IndexError):
                    continue
                if text and is_honest(bullet["original"], text):
                    bullet["rewrite"] = text
        except llm.LLMError as exc:
            warnings.append(f"{exc}. Showing tips without rewrites.")
    return bullets, warnings


def gap_advice(rows: list[dict]) -> list[dict]:
    advice = []
    for r in rows:
        if r["status"] == "match":
            continue
        if r["status"] == "partial":
            text = (f"{r['note']}. Build one small feature with {r['skill']} so you can explain "
                    "the differences.")
        else:
            text = (f"If you have used {r['skill']}, add it with proof. If not, build a small "
                    "project with it before listing it.")
        advice.append({"skill": r["skill"], "required": r["required"], "advice": text})
    return advice
