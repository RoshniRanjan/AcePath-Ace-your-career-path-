"""Save reports and job applications in SQLite (a database in one file, nothing to install)."""
import json
import sqlite3
from contextlib import closing

from . import config

STATUSES = ["Saved", "Applied", "Online test", "Interview", "Offer", "Rejected"]
APP_FIELDS = ("company", "role", "status", "applied_on", "report_id", "score", "notes", "followed_up_on")


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(config.DB_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY, title TEXT, "
                "score INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS applications (id INTEGER PRIMARY KEY, company TEXT, "
                "role TEXT, status TEXT, applied_on TEXT, report_id INTEGER, score INTEGER, "
                "notes TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)")
    con.execute("CREATE TABLE IF NOT EXISTS resumes (id INTEGER PRIMARY KEY, name TEXT, score INTEGER, "
                "created TEXT DEFAULT CURRENT_TIMESTAMP, lines TEXT, health TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS attempts (id INTEGER PRIMARY KEY, question_id TEXT, skill TEXT, "
                "score INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP)")
    # Databases made before follow-up reminders lack this column, so add it.
    columns = {row[1] for row in con.execute("PRAGMA table_info(applications)")}
    if "followed_up_on" not in columns:
        con.execute("ALTER TABLE applications ADD COLUMN followed_up_on TEXT")
    return con


def save(title: str, report: dict) -> int:
    with closing(_connect()) as con, con:
        return con.execute("INSERT INTO reports (title, score, report) VALUES (?, ?, ?)",
                           (title, report["score"], json.dumps(report))).lastrowid


def all_reports() -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute("SELECT id, title, score, created FROM reports ORDER BY id DESC").fetchall()
    return [dict(zip(("id", "title", "score", "created"), r)) for r in rows]


def get(report_id: int) -> dict | None:
    with closing(_connect()) as con:
        row = con.execute("SELECT report FROM reports WHERE id = ?", (report_id,)).fetchone()
    return json.loads(row[0]) if row else None


def delete(report_id: int) -> bool:
    with closing(_connect()) as con, con:
        return con.execute("DELETE FROM reports WHERE id = ?", (report_id,)).rowcount > 0


# ---- Job tracker. The match score is copied in, so it stays if the report is deleted.

def add_application(item: dict) -> int:
    with closing(_connect()) as con, con:
        return con.execute(
            f"INSERT INTO applications ({', '.join(APP_FIELDS)}) VALUES ({', '.join('?' * len(APP_FIELDS))})",
            [item.get(f) for f in APP_FIELDS]).lastrowid


def all_applications() -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute(f"SELECT id, {', '.join(APP_FIELDS)}, created FROM applications "
                           "ORDER BY id DESC").fetchall()
    return [dict(zip(("id", *APP_FIELDS, "created"), r)) for r in rows]


def update_application(app_id: int, changes: dict) -> bool:
    changes = {k: v for k, v in changes.items() if k in APP_FIELDS}
    if not changes:
        return False
    # Column names come from APP_FIELDS only, never from the request, so this is safe.
    sets = ", ".join(f"{k} = ?" for k in changes)
    with closing(_connect()) as con, con:
        return con.execute(f"UPDATE applications SET {sets} WHERE id = ?",
                           [*changes.values(), app_id]).rowcount > 0


def delete_application(app_id: int) -> bool:
    with closing(_connect()) as con, con:
        return con.execute("DELETE FROM applications WHERE id = ?", (app_id,)).rowcount > 0


# ---- Saved resumes: upload once, use on every page.

def save_resume(name: str, lines: list[str], health: dict) -> int:
    with closing(_connect()) as con, con:
        return con.execute("INSERT INTO resumes (name, score, lines, health) VALUES (?, ?, ?, ?)",
                           (name, health["score"], json.dumps(lines), json.dumps(health))).lastrowid


def all_resumes() -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute("SELECT id, name, score, created FROM resumes ORDER BY id DESC").fetchall()
    return [dict(zip(("id", "name", "score", "created"), r)) for r in rows]


def get_resume(resume_id: int) -> dict | None:
    with closing(_connect()) as con:
        row = con.execute("SELECT id, name, score, created, lines, health FROM resumes WHERE id = ?",
                          (resume_id,)).fetchone()
    if not row:
        return None
    return {"id": row[0], "name": row[1], "score": row[2], "created": row[3],
            "lines": json.loads(row[4]), "health": json.loads(row[5])}


def delete_resume(resume_id: int) -> bool:
    with closing(_connect()) as con, con:
        return con.execute("DELETE FROM resumes WHERE id = ?", (resume_id,)).rowcount > 0


def full_reports() -> list[dict]:
    """Every saved report with its id, for totals on the dashboard."""
    with closing(_connect()) as con:
        rows = con.execute("SELECT id, title, created, report FROM reports ORDER BY id").fetchall()
    return [{**json.loads(r[3]), "id": r[0], "title": r[1], "created": r[2]} for r in rows]


# ---- Mock interview attempts, for practice totals.

def save_attempt(question_id: str | None, skill: str, score: int) -> None:
    with closing(_connect()) as con, con:
        con.execute("INSERT INTO attempts (question_id, skill, score) VALUES (?, ?, ?)",
                    (question_id, skill, score))


def all_attempts() -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute("SELECT question_id, skill, score, created FROM attempts ORDER BY id").fetchall()
    return [dict(zip(("question_id", "skill", "score", "created"), r)) for r in rows]
