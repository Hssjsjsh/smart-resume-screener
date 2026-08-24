from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models import Resume, Job, Match
from app.schemas import MatchRequest, MatchOut
from app.matcher import compute_match

router = APIRouter(prefix="/match", tags=["match"])


@router.post("", response_model=MatchOut)
def create_match(req: MatchRequest, db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == req.resume_id).first()
    job = db.query(Job).filter(Job.id == req.job_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    result = compute_match(resume.raw_text, job.description)

    db_match = Match(
        resume_id=resume.id,
        job_id=job.id,
        score=result["score"],
        justification=result["justification"],
        matched_skills=result.get("matched_skills", ""),
        missing_skills=result.get("missing_skills", ""),
        method_used=result["method_used"],
    )
    db.add(db_match)
    db.commit()
    db.refresh(db_match)
    return db_match


@router.get("/shortlist", response_model=list[MatchOut])
def shortlist(
    job_id: int = Query(...),
    min_score: float = Query(6.0, description="Minimum score (1-10) to be shortlisted"),
    db: Session = Depends(get_db),
):
    matches = (
        db.query(Match)
        .filter(Match.job_id == job_id, Match.score >= min_score)
        .order_by(Match.score.desc())
        .all()
    )
    return matches


@router.get("/all", response_model=list[MatchOut])
def all_matches(job_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Match)
    if job_id:
        q = q.filter(Match.job_id == job_id)
    return q.order_by(Match.score.desc()).all()
