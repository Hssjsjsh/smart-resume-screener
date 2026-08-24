from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ResumeOut(BaseModel):
    id: int
    filename: str
    candidate_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: Optional[str] = None
    education: Optional[str] = None
    experience_years: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class JobCreate(BaseModel):
    title: str
    description: str


class JobOut(BaseModel):
    id: int
    title: str
    description: str
    required_skills: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class MatchRequest(BaseModel):
    resume_id: int
    job_id: int


class MatchOut(BaseModel):
    id: int
    resume_id: int
    job_id: int
    score: float
    justification: str
    matched_skills: Optional[str] = None
    missing_skills: Optional[str] = None
    method_used: str
    created_at: datetime

    class Config:
        from_attributes = True
