# Smart Resume Screener

Parses resumes (PDF/text), extracts structured data (skills, education,
experience), and computes a 1–10 fit score against a job description with
a justification — built with FastAPI.

## Architecture

```
Client (curl / Postman / Swagger UI)
        │
        ▼
   FastAPI app (app/main.py)
        │
   ┌────┼─────────────┬───────────────┐
   ▼    ▼              ▼               ▼
resumes  jobs         match          SQLite DB
route    route        route        (resumes, jobs,
   │        │            │           matches tables)
   ▼        ▼            ▼
extractor.py         matcher.py
(PDF/text parsing,   (LLM prompt call, with
 skill/edu/exp        local TF-IDF + skill-
 regex extraction)    overlap fallback)
```

- **`app/extractor.py`** — extracts raw text from PDF/TXT resumes
  (via `pdfplumber`), then pulls out name, email, phone, skills,
  education, and years of experience using a skill vocabulary +
  regex heuristics.
- **`app/matcher.py`** — the scoring engine. See **LLM Usage** below.
- **`app/models.py` / `database.py`** — SQLAlchemy models + SQLite
  storage for parsed resumes, jobs, and computed matches.
- **`app/routes/`** — REST API endpoints (see below).

## LLM Usage

The assignment brief specifies using an LLM to compute the match score.
This project calls an LLM (Anthropic Claude or OpenAI GPT, whichever
API key is configured) with the following prompt:

```
You are an expert technical recruiter.

Compare the following resume with this job description and rate the
candidate's fit on a scale of 1-10, with a short justification.

Resume:
---
{resume_text}
---

Job Description:
---
{jd_text}
---

Respond ONLY with valid JSON in this exact format, no extra text:
{"score": <integer 1-10>, "justification": "<2-3 sentence explanation citing specific matching or missing skills>"}
```

**No API key required to run/demo this project.** If `ANTHROPIC_API_KEY`
or `OPENAI_API_KEY` is not set (see `.env.example`), `matcher.py`
automatically falls back to a local, offline scorer: TF-IDF cosine
similarity between resume and job-description text, blended with
extracted skill overlap, scaled to a 1–10 score with an auto-generated
justification listing matched/missing skills. Every match record stores
which method (`llm` or `local-tfidf`) was actually used, for transparency.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# optional — enables real LLM scoring instead of the local fallback
cp .env.example .env
# edit .env and set ANTHROPIC_API_KEY or OPENAI_API_KEY

uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000/docs for interactive Swagger UI.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/resumes/upload` | Upload a resume (`.pdf` or `.txt`), auto-parsed and stored |
| GET | `/resumes` | List all parsed resumes |
| GET | `/resumes/{id}` | Get one parsed resume |
| POST | `/jobs` | Create a job description (`{"title", "description"}`) |
| GET | `/jobs` | List all job descriptions |
| POST | `/match` | Compute match score: `{"resume_id", "job_id"}` |
| GET | `/match/shortlist?job_id=&min_score=` | Shortlisted candidates above `min_score`, sorted by score |
| GET | `/match/all?job_id=` | All computed matches |

## Example walkthrough

```bash
# 1. Upload a resume
curl -X POST http://127.0.0.1:8000/resumes/upload \
  -F "file=@sample_data/sample_resume.txt"

# 2. Create a job description
curl -X POST http://127.0.0.1:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"title":"Backend Engineer","description":"Need Python, FastAPI, PostgreSQL, Docker, AWS, REST API. Kubernetes a plus."}'

# 3. Compute the match
curl -X POST http://127.0.0.1:8000/match \
  -H "Content-Type: application/json" \
  -d '{"resume_id":1,"job_id":1}'

# 4. Get shortlisted candidates for the job
curl "http://127.0.0.1:8000/match/shortlist?job_id=1&min_score=6"
```

A sample resume is included at `sample_data/sample_resume.txt` for quick testing.

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn
- **Storage:** SQLite via SQLAlchemy
- **Resume parsing:** pdfplumber (PDF text extraction) + regex
- **Matching:** LLM API call (Anthropic/OpenAI) with local TF-IDF
  (scikit-learn) fallback
