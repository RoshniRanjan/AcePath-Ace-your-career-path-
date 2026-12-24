"""STEP 6 - Question maker and the mock interview scorer."""
import re

from . import llm, rag


def make_questions(rows: list[dict], limit: int = 10) -> tuple[list[dict], list[str]]:
    """Every question comes from a skill in this JD. Gaps are asked first."""
    out, warnings, no_bank = [], [], []
    for row in rows:
        if len(out) >= limit:
            break
        hits = rag.find_questions(row["skill"], row["jd_line"])
        if hits:
            q = hits[0]
            out.append({"id": q["id"], "skill": q["skill"], "level": q["level"],
                        "question": q["question"], "source": "question bank", "why": row["status"]})
        else:
            item = {"id": None, "skill": row["skill"], "level": "medium",
                    "question": f"Tell me about a time you used {row['skill']}. What problem did it solve?",
                    "source": "template", "why": row["status"]}
            out.append(item)
            no_bank.append((item, row["jd_line"]))
    if no_bank and llm.enabled():
        listing = "\n".join(f"{i}: skill={q['skill']} | JD says: {line}"
                            for i, (q, line) in enumerate(no_bank))
        try:
            reply = llm.ask_json(
                "You are a technical interviewer. Write one clear question per item, based on the JD line.",
                'Return {"questions": [{"index": 0, "text": "..."}]}\n<data>\n' + listing + "\n</data>")
            items = reply.get("questions")
            for item in items if isinstance(items, list) else []:
                try:
                    target, text = no_bank[int(item["index"])][0], str(item["text"]).strip()
                except (KeyError, TypeError, ValueError, IndexError):
                    continue
                if text:
                    target.update(question=text, source="LLM")
        except llm.LLMError as exc:
            warnings.append(f"{exc}. Used template questions.")
    return out, warnings


def _has(answer: str, keyword: str) -> bool:
    # Match from the start of a word, so "scal" finds "scaling" but "top" does not match "stop".
    return re.search(rf"(?<!\w){re.escape(keyword)}", answer, re.I) is not None


def score_answer(question: str, answer: str, question_id: str | None = None) -> dict:
    entry = rag.QUESTIONS.get(question_id or "")
    points = entry["points"] if entry else []
    names = [p["point"] for p in points]
    if entry:
        question = entry["question"]

    if llm.enabled():
        try:
            reply = llm.ask_json(
                "You are a fair technical interviewer. Judge meaning, not exact words. "
                "An answer that is wrong or off-topic gets a low score.",
                'Return {"score": 0-10, "covered": [], "missed": [], "feedback": "2 short sentences", '
                f'"follow_up": "one question"}}\nExpected points: {names or "use your own knowledge"}\n'
                f"Question: {question}\n<data>\n{answer}\n</data>")
            return {"score": max(0, min(10, round(float(reply["score"])))),
                    "covered": [str(x) for x in reply.get("covered") or []],
                    "missed": [str(x) for x in reply.get("missed") or []],
                    "feedback": str(reply.get("feedback", "")),
                    "follow_up": str(reply.get("follow_up", "")), "judge": "LLM"}
        except (llm.LLMError, KeyError, TypeError, ValueError):
            pass   # fall back to keyword scoring below

    if not entry:
        return {"score": None, "covered": [], "missed": [], "judge": "none",
                "feedback": "This question needs an LLM to score. Add one in .env.",
                "follow_up": "Can you give a specific example, with the result?"}
    covered = [p["point"] for p in points if any(_has(answer, k) for k in p["keywords"])]
    missed = [n for n in names if n not in covered]
    return {"score": round(10 * len(covered) / len(points)), "covered": covered, "missed": missed,
            "feedback": f"You covered {len(covered)} of {len(points)} key points.",
            "follow_up": (f"Can you explain this point: {missed[0]}?" if missed
                          else "Can you give an example from your own project?"),
            "judge": "keywords"}
