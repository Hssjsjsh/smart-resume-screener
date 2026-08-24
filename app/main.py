from fastapi import FastAPI
from app.database import engine, Base
from app.routes import resumes, jobs, match

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Smart Resume Screener",
    description="Parses resumes, extracts skills, and matches candidates to a job description using an LLM-based (or offline fallback) scoring engine.",
    version="1.0.0",
)

app.include_router(resumes.router)
app.include_router(jobs.router)
app.include_router(match.router)


@app.get("/")
def root():
    return {
        "service": "Smart Resume Screener",
        "docs": "/docs",
        "endpoints": [
            "POST /resumes/upload",
            "GET /resumes",
            "POST /jobs",
            "GET /jobs",
            "POST /match",
            "GET /match/shortlist?job_id=&min_score=",
        ],
    }
