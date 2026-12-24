"""Interview prep pack: one PDF to read before the interview.

It holds the job details, your best proof for each skill, how to answer about gaps,
the likely questions with the points a good answer covers, and the tailoring tips.
"""
import io
from datetime import date
from html import escape

import pymupdf as fitz

from . import rag
from .cover_letter import best_proof

CSS = """
* { font-family: sans-serif; }
body { font-size: 10.5pt; line-height: 1.35; }
h1 { font-size: 18pt; margin-bottom: 2pt; }
h2 { font-size: 13pt; margin-top: 14pt; margin-bottom: 4pt; border-bottom: 1px solid #999; }
p.meta { color: #555; margin-top: 0; }
li { margin-bottom: 3pt; }
td { padding: 2pt 8pt 2pt 0; vertical-align: top; }
.muted { color: #555; }
"""
LABELS = {"experience": "Experience", "freshers": "Freshers", "salary": "Salary", "location": "Location",
          "work_mode": "Work mode", "notice": "Notice period", "education": "Education"}


def _t(text) -> str:
    """Escape for HTML. The built-in PDF font has no rupee sign, so write Rs."""
    return escape(str(text)).replace("₹", "Rs. ")


def _html(report: dict) -> str:
    lines = report.get("resume_lines") or []
    rows = report["skills"]
    score = "–" if report["score"] is None else f"{report['score']}%"
    parts = [f"<h1>Interview prep: {_t(report.get('title') or 'Job')}</h1>",
             f"<p class='meta'>Match score {score} · made on {date.today():%d %b %Y}</p>"]

    job = {k: v for k, v in (report.get("job") or {}).items() if k in LABELS}
    if job:
        cells = "".join(f"<tr><td><b>{LABELS[k]}</b></td><td>{_t(v['value'])}</td></tr>" for k, v in job.items())
        parts.append(f"<h2>The job</h2><table>{cells}</table>")

    matched = [r for r in rows if r["status"] == "match"]
    if matched:
        items = []
        for r in matched:
            line, kind = best_proof(r["skill"], lines, r["proof"])
            how = "" if kind == "used" else " <span class='muted'>(only listed. Prepare a real example.)</span>"
            items.append(f"<li><b>{_t(r['skill'])}</b>: {_t(line or 'see resume')}{how}</li>")
        parts.append("<h2>Your proof: talk about these</h2><ul>" + "".join(items) + "</ul>")

    gaps = [r for r in rows if r["status"] != "match"]
    if gaps:
        items = []
        for r in gaps:
            kind = "required" if r["required"] else "good to have"
            if r["status"] == "partial":
                tip = (f"Say honestly that you have not used it, then explain what you did with "
                       f"{_t(r.get('source') or 'the similar skill')} and how it compares.")
            else:
                tip = "Say honestly that you have not used it yet, and what you are doing to learn it."
            items.append(f"<li><b>{_t(r['skill'])}</b> ({kind}): {tip}</li>")
        parts.append("<h2>Gaps: how to answer</h2><ul>" + "".join(items) + "</ul>")

    if report.get("questions"):
        items = []
        for q in report["questions"]:
            entry = rag.QUESTIONS.get(q.get("id") or "")
            points = "".join(f"<li>{_t(p['point'])}</li>" for p in entry["points"]) if entry else \
                "<li>Give a real example: the problem, what you did, and the result.</li>"
            items.append(f"<li><b>{_t(q['skill'])}</b>: {_t(q['question'])}"
                         f"<ul class='muted'>{points}</ul></li>")
        parts.append("<h2>Likely questions and what a good answer covers</h2><ol>" + "".join(items) + "</ol>")

    if report.get("tailor"):
        items = "".join(f"<li><b>{_t(t['title'])}</b>. {_t(t['detail'])}</li>" for t in report["tailor"])
        parts.append("<h2>Before you apply: resume changes</h2><ul>" + items + "</ul>")
    return "<body>" + "".join(parts) + "</body>"


def build(report: dict) -> bytes:
    buffer = io.BytesIO()
    story = fitz.Story(html=_html(report), user_css=CSS)
    writer = fitz.DocumentWriter(buffer)
    page = fitz.paper_rect("a4")
    area = page + (48, 48, -48, -48)
    more = True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(area)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()
