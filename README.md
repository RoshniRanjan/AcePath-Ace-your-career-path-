# AcePath: Ace your career path

A career intelligence agent for students and early-career job seekers. It reads your resume, checks
that every skill has evidence behind it, matches you with real job posts, finds your skill gaps,
tailors your resume to each job, and prepares you for interviews. Nothing it suggests adds a skill or
number your resume does not have.

## Pages

| Section | Page | What it does |
|---|---|---|
| | Dashboard | Resume score, job match, ATS score, applications, practice, recent reports |
| Resume | Resume Analyzer | Health score in 5 areas, evidence check of every skill, fixes, editable resume text |
| | Resume Optimizer | For one job: tailoring tips, ATS keywords, better bullets, cover letter |
| | Resume History | Saved resume versions, job reports, and score progress over time |
| Jobs | Job Matcher | Match with one job post, or compare up to 5 and find your best fit |
| | Skill Gap Analysis | Skills missing across every job you checked, with one-week learning plans |
| | Job Tracker | Applications, reminders for today, follow-up messages, CSV export |
| Prepare | Mock Interview | Questions for a job or core CS topics (OOP, DBMS, OS, networks), scored answers |
| | AI Career Assistant | Chat about your resume (needs an AI model, see Settings) |
| Account | Settings | AI model status and setup |

## Features

Upload a resume and a job description (JD). The agent finds matching skills with proof, shows gaps,
improves weak bullets and runs a mock interview. It also:

- **Reads Indian job posts** (Naukri, LinkedIn India and similar): experience in years, salary in LPA,
  notice period, location, work mode and degree, and checks your degree against it.
- **Compares one resume with 2 to 5 jobs**, ranks them, and lists the skills missing in most of them.
- **Writes a cover letter** where every point quotes a line from your resume. An LLM may polish it,
  but its version is rejected if it adds a skill or number your resume does not have.
- **Tracks your applications**: company, role, status, date, match score and notes, with CSV export.
  It reminds you what needs action today (follow up after 7 days, apply to saved jobs, prepare for
  interviews) and gives a follow-up message to copy.
- **Checks ATS keywords**: which exact words of the job post your resume does not use. It never asks you
  to add a skill you only have something similar to.
- **Tailors your resume to the job**: which project to move up, what to say in your summary, which skills
  need a real example, and what to shorten.
- **Makes an interview prep pack (PDF)**: the job, your proof for each skill, how to answer about gaps,
  and the likely questions with the points a good answer covers.
- **Plans one week of learning** for each missing skill, built around a project already on your resume.
- **Charts your progress**: re-check the same job with an updated resume and see your score over time.

## Run it (Python 3.10 or newer)

```
cd resume-agent
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # Mac / Linux
pip install -r requirements.txt
```

Start the backend:

```
uvicorn app.main:app --reload
```

Open a **second** terminal, activate `.venv` again, and start the web page:

```
streamlit run frontend/streamlit_app.py
```

Open http://localhost:8501 and press **Try it with the sample resume** on the Dashboard. Then open
**Job Matcher** and tick **Use a sample Naukri-style job post**.
The first run downloads a small embedding model, so it needs internet.

With Docker instead: `docker compose up --build`

## Add an LLM (optional)

Copy `env.example` to `.env` and fill in one service. Without an LLM you still get matching, gaps,
tips, questions and keyword scoring. With one you also get rewritten bullets, skills outside the
built-in list, new questions and meaning-based scoring.

A cloud LLM receives the resume text. Use Ollama to keep it on your laptop.

## Architecture

```
Streamlit page -> FastAPI -> parser -> LangGraph agent -> SQLite
                                          |
                 extract -> match and find gaps -> improve bullets  <- RAG (ChromaDB)
                                               \-> make questions   <- RAG (ChromaDB)
```

| File | Job |
|---|---|
| `app/parser.py` | Reads PDF/DOCX/TXT, removes hidden text and AI-tricking lines |
| `app/skills.py` | Finds skills and keeps the line as proof |
| `app/matcher.py` | Match = 1, similar = 0.5, missing = 0. "Good to have" skills count half |
| `app/rag.py` | Finds the best questions and tips |
| `app/improver.py` | Finds weak bullets, rejects rewrites that add skills or numbers |
| `app/questions.py` | Makes questions and scores answers |
| `app/graph.py` | Connects all steps |
| `app/jd_details.py` | Reads experience, LPA salary, notice period, location and degree from Indian job posts |
| `app/compare.py` | Ranks several jobs for one resume and finds skills missing in most of them |
| `app/cover_letter.py` | Picks the best resume line for each skill and rejects LLM letters that add facts |
| `app/ats.py` | Finds the exact job-post words the resume does not use |
| `app/tailor.py` | Suggests what to move up, mention, prove or shorten for one job |
| `app/resume_sections.py` | Splits a resume into sections and entries (one job or project each) |
| `app/learning.py` | One-week learning plan per missing skill (plans in `data/learning_plans.json`) |
| `app/reminders.py` | Decides which applications need action today |
| `app/prep_pack.py` | Builds the interview prep PDF |
| `app/resume_health.py` | Resume score in 5 areas and the evidence check (proven skills vs listed only) |
| `app/assistant.py` | Career assistant: sends the numbered resume and report to the AI model as data |
| `app/db.py` | Saves resumes, reports, applications and interview attempts in SQLite |
| `frontend/streamlit_app.py` | Sidebar navigation and the current resume |
| `frontend/ui.py` | Shared pieces used by every page |
| `frontend/app_pages/` | One file per page |
| `data/` | Skill list, question bank, tips and sample jobs. Add your own here |

## Check accuracy and tests

```
python -m eval.evaluate
python -m pytest
```

Result on the 12 starter pairs, without an LLM:

| | Baseline F1 | This project F1 |
|---|---|---|
| Skills found in JD | 93% | 98% |
| Skill gaps found | 56% | 89% |

These 12 pairs are short, made-up examples written along with the code. Label about 50 real pairs
in `eval/labelled_pairs.json` before quoting a number on a resume or in an interview.

## Known limits

- Scanned PDFs need OCR, which is not included.
- "AWS or Azure" is read as two separate skills.
- Keyword scoring (no LLM) can be fooled by an answer that only lists the right words.
- Job posts are pasted, not fetched from Naukri by link. Job sites block automated fetching.
- The cover letter template is a draft to edit, not a letter to send as it is.
- There is no login. Add one before putting it online, because every visitor can see all reports.
