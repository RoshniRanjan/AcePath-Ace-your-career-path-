"""FastAPI backend. Open http://localhost:8000/docs to try each endpoint."""
from datetime import date
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from collections import Counter

from . import (assistant, ats, compare, config, cover_letter, db, embeddings, jd_details, learning,
               llm, prep_pack, rag, reminders, resume_health, tailor)
from .graph import analyse
from .parser import ParseError, clean_lines, parse_file
from .questions import score_answer

app = FastAPI(title="CareerPilot AI")
MAX_JOBS = 5
Status = Literal[tuple(db.STATUSES)]


class Answer(BaseModel):
    question: str = Field(max_length=1000)
    answer: str = Field(min_length=1, max_length=5000)
    question_id: str | None = None
    skill: str | None = Field(None, max_length=60)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    resume_id: int | None = None
    report_id: int | None = None


class LetterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    company: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=120)


class Application(BaseModel):
    company: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=120)
    status: Status = "Saved"
    applied_on: date | None = None
    report_id: int | None = None
    notes: str = Field("", max_length=2000)


class ApplicationChange(BaseModel):
    company: str | None = Field(None, min_length=1, max_length=120)
    role: str | None = Field(None, min_length=1, max_length=120)
    status: Status | None = None
    applied_on: date | None = None
    notes: str | None = Field(None, max_length=2000)


def _read(upload: UploadFile) -> dict:
    data = upload.file.read(config.MAX_FILE_MB * 1024 * 1024 + 1)
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {config.MAX_FILE_MB} MB.")
    try:
        return parse_file(upload.filename or "", data)
    except ParseError as exc:
        raise HTTPException(422, str(exc)) from exc


def _resume(resume: UploadFile | None, resume_id: int | None) -> dict:
    """A resume from an upload, or one saved earlier."""
    if resume is not None:
        return _read(resume)
    if resume_id is not None:
        saved = db.get_resume(resume_id)
        if not saved:
            raise HTTPException(404, "Resume not found.")
        return {"lines": saved["lines"], "warnings": [], "resume_id": resume_id}
    raise HTTPException(422, "Please upload a resume or choose a saved one.")


def _run(resume_doc: dict, jd_doc: dict, title: str | None = None) -> dict:
    """Analyse one resume against one JD and save the report."""
    report = analyse(resume_doc["lines"], jd_doc["lines"], resume_doc["warnings"] + jd_doc["warnings"])
    report["job"] = jd_details.extract(jd_doc["lines"], resume_doc["lines"])
    report["resume_lines"] = resume_doc["lines"]    # the cover letter quotes from these
    report["jd_lines"] = jd_doc["lines"]            # kept so the job can be re-checked later
    report["title"] = (title or jd_doc["lines"][0])[:80]
    report["ats"] = ats.check(report, jd_doc["lines"], resume_doc["lines"])
    report["tailor"] = tailor.suggest(report, resume_doc["lines"])
    report["resume_id"] = resume_doc.get("resume_id")
    report["id"] = db.save(report["title"], report)
    return report


@app.get("/health")
def health():
    return {"ok": True, "llm": config.LLM_MODEL if llm.enabled() else "off",
            "embeddings": "semantic" if embeddings.semantic() else "simple"}


@app.post("/analyze")
def analyze(resume: UploadFile | None = File(None), resume_id: int | None = Form(None),
            jd_text: str = Form("", max_length=30000), jd_file: UploadFile | None = File(None)):
    resume_doc = _resume(resume, resume_id)
    jd_doc = _read(jd_file) if jd_file else clean_lines(jd_text.splitlines())
    if not jd_doc["lines"]:
        raise HTTPException(422, "Please add a job description.")
    return _run(resume_doc, jd_doc)


@app.post("/compare")
def compare_jobs(resume: UploadFile | None = File(None), resume_id: int | None = Form(None),
                 jd_texts: list[str] = Form(...), titles: list[str] = Form([])):
    """One resume against 2 to 5 job descriptions. Each one is saved as a normal report."""
    jds = [clean_lines(t[:30000].splitlines()) for t in jd_texts]
    jds = [(i, jd) for i, jd in enumerate(jds) if jd["lines"]]
    if not 2 <= len(jds) <= MAX_JOBS:
        raise HTTPException(422, f"Please add between 2 and {MAX_JOBS} job descriptions.")
    resume_doc = _resume(resume, resume_id)
    jobs = []
    for i, jd in jds:
        title = titles[i].strip() if i < len(titles) and titles[i].strip() else None
        report = _run(resume_doc, jd, title)
        jobs.append(compare.summarise(report["title"], report))
    return compare.rank(jobs)


@app.post("/reports/{report_id}/cover-letter")
def letter(report_id: int, body: LetterRequest):
    found = db.get(report_id)
    if not found:
        raise HTTPException(404, "Report not found.")
    return cover_letter.write(found, body.name, body.company, body.role)


@app.post("/reports/{report_id}/recheck")
def recheck(report_id: int, resume: UploadFile = File(...)):
    """Same job, updated resume. The new report keeps the title, so progress can be charted."""
    found = db.get(report_id)
    if not found:
        raise HTTPException(404, "Report not found.")
    if not found.get("jd_lines"):
        raise HTTPException(422, "This report is too old to re-check. Paste the job description again.")
    return _run(_read(resume), {"lines": found["jd_lines"], "warnings": []}, found.get("title"))


@app.get("/reports/{report_id}/prep-pack.pdf")
def prep(report_id: int):
    found = db.get(report_id)
    if not found:
        raise HTTPException(404, "Report not found.")
    return Response(prep_pack.build(found), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="interview_prep.pdf"'})


@app.get("/learning-plan")
def learning_plan(skill: str = "", report_id: int | None = None):
    if not 0 < len(skill) <= 60:
        raise HTTPException(422, "Please give a skill.")
    found = db.get(report_id) if report_id else None
    return learning.plan(skill, (found or {}).get("resume_lines"))


@app.post("/interview/score")
def interview(body: Answer):
    result = score_answer(body.question, body.answer, body.question_id)
    if result["score"] is not None:
        skill = (rag.QUESTIONS.get(body.question_id or "") or {}).get("skill") or body.skill or "Other"
        db.save_attempt(body.question_id, skill, result["score"])
    return result


@app.get("/questions")
def questions_for(skill: str):
    """Every bank question for one skill, e.g. for core CS practice."""
    found = [{"id": q["id"], "skill": q["skill"], "level": q["level"], "question": q["question"]}
             for q in rag.QUESTIONS.values() if q["skill"] == skill]
    if not found:
        raise HTTPException(404, f"No questions for {skill} yet.")
    return found


# ---- Saved resumes

@app.post("/resumes")
def add_resume(resume: UploadFile = File(...)):
    doc = _read(resume)
    health = resume_health.analyse(doc["lines"])
    health["warnings"] = doc["warnings"]
    resume_id = db.save_resume((resume.filename or "resume")[:80], doc["lines"], health)
    return db.get_resume(resume_id)


@app.get("/resumes")
def resumes():
    return db.all_resumes()


@app.get("/resumes/{resume_id}")
def get_resume(resume_id: int):
    found = db.get_resume(resume_id)
    if not found:
        raise HTTPException(404, "Resume not found.")
    return found


@app.delete("/resumes/{resume_id}")
def remove_resume(resume_id: int):
    if not db.delete_resume(resume_id):
        raise HTTPException(404, "Resume not found.")
    return {"deleted": resume_id}


# ---- Across all jobs

@app.get("/skill-gaps")
def skill_gaps():
    """Skills missing across every job analysed, most common first."""
    reports = db.full_reports()
    missing, required, similar = Counter(), Counter(), Counter()
    for r in reports:
        for row in r["skills"]:
            if row["status"] == "missing":
                missing[row["skill"]] += 1
                required[row["skill"]] += row["required"]
            elif row["status"] == "partial":
                similar[row["skill"]] += 1
    return {"jobs": len(reports), "gaps": [
        {"skill": s, "missing_in": n, "required_in": required[s], "similar_in": similar[s]}
        for s, n in missing.most_common()]}


@app.get("/dashboard")
def dashboard():
    reports, attempts = db.full_reports(), db.all_attempts()
    apps, saved = db.all_applications(), db.all_resumes()
    scored = [r for r in reports if r["score"] is not None]
    ats_scores = [r["ats"]["score"] for r in reports if r.get("ats") and r["ats"]["score"] is not None]
    avg = lambda xs: round(sum(xs) / len(xs)) if xs else None
    best = max(scored, key=lambda r: r["score"], default=None)
    return {
        "resumes": len(saved), "latest_resume": saved[0] if saved else None,
        "reports": len(reports), "average_match": avg([r["score"] for r in scored]),
        "best_match": {"title": best["title"], "score": best["score"], "id": best["id"]} if best else None,
        "average_ats": avg(ats_scores),
        "applications": len(apps), "reminders": len(reminders.due(apps)),
        "interviews": sum(a["status"] in ("Online test", "Interview") for a in apps),
        "offers": sum(a["status"] == "Offer" for a in apps),
        "practised": len(attempts), "practice_average": (round(sum(a["score"] for a in attempts) / len(attempts), 1)
                                                         if attempts else None),
        "trend": [{"id": r["id"], "title": r["title"], "score": r["score"], "created": r["created"]} for r in scored],
        "recent": [{"id": r["id"], "title": r["title"], "score": r["score"], "created": r["created"]}
                   for r in reversed(reports[-5:])],
    }


@app.post("/assistant")
def chat(body: ChatRequest):
    if not llm.enabled():
        raise HTTPException(503, "The assistant needs an AI model. Add one in the .env file (see Settings).")
    resume = db.get_resume(body.resume_id) if body.resume_id else None
    report = db.get(body.report_id) if body.report_id else None
    try:
        text = assistant.reply([m.model_dump() for m in body.messages], resume, report)
    except llm.LLMError as exc:
        raise HTTPException(502, f"{exc}. Check the AI model settings in .env.") from exc
    return {"reply": text}


@app.get("/reports")
def reports():
    return db.all_reports()


@app.get("/reports/{report_id}")
def report(report_id: int):
    found = db.get(report_id)
    if not found:
        raise HTTPException(404, "Report not found.")
    return {**found, "id": report_id}


@app.delete("/reports/{report_id}")
def remove(report_id: int):
    if not db.delete(report_id):
        raise HTTPException(404, "Report not found.")
    return {"deleted": report_id}


# ---- Job tracker

@app.get("/applications")
def applications():
    return db.all_applications()


@app.get("/applications/reminders")
def application_reminders():
    return reminders.due(db.all_applications())


@app.post("/applications/{app_id}/followed-up")
def followed_up(app_id: int):
    if not db.update_application(app_id, {"followed_up_on": date.today().isoformat()}):
        raise HTTPException(404, "Application not found.")
    return {"updated": app_id}


@app.post("/applications")
def add_application(body: Application):
    item = body.model_dump()
    item["applied_on"] = body.applied_on.isoformat() if body.applied_on else None
    if body.report_id is not None:
        found = db.get(body.report_id)
        if not found:
            raise HTTPException(404, "Report not found.")
        item["score"] = found["score"]
    return {"id": db.add_application(item)}


@app.patch("/applications/{app_id}")
def change_application(app_id: int, body: ApplicationChange):
    # Only the date and notes may be cleared. Company, role and status always keep a value.
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items()
               if v is not None or k in ("applied_on", "notes")}
    if "applied_on" in changes and changes["applied_on"] is not None:
        changes["applied_on"] = changes["applied_on"].isoformat()
    if not changes:
        raise HTTPException(422, "Nothing to change.")
    if not db.update_application(app_id, changes):
        raise HTTPException(404, "Application not found.")
    return {"updated": app_id}


@app.delete("/applications/{app_id}")
def remove_application(app_id: int):
    if not db.delete_application(app_id):
        raise HTTPException(404, "Application not found.")
    return {"deleted": app_id}
