"""
Resume parsing utilities.

Responsible for turning a raw resume file (PDF or .txt) into structured
data: contact info, skills, education, years of experience.

Skill/education extraction here is keyword + regex based (fast, free,
no external API needed). The *matching/scoring* step (see matcher.py)
is what uses the LLM-style prompt.
"""
import re
import pdfplumber
from typing import Optional

# A reasonably broad skill vocabulary for a tech-hiring context.
# Kept as a flat list so it doubles as the vocabulary used for
# matched/missing skill comparison in matcher.py.
SKILL_DB = [
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
    "sql", "nosql", "mongodb", "postgresql", "mysql", "sqlite", "redis",
    "html", "css", "react", "angular", "vue", "next.js", "node.js", "express",
    "django", "flask", "fastapi", "spring boot", "spring",
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ci/cd",
    "git", "github", "gitlab", "linux", "bash",
    "machine learning", "deep learning", "nlp", "computer vision",
    "tensorflow", "pytorch", "scikit-learn", "pandas", "numpy",
    "llm", "prompt engineering", "langchain", "openai api",
    "rest api", "graphql", "microservices", "system design",
    "agile", "scrum", "jira",
    "data structures", "algorithms", "oop",
    "android", "ios", "flutter", "react native", "swift", "kotlin",
    "excel", "power bi", "tableau", "spark", "hadoop", "airflow",
    "unit testing", "pytest", "junit", "selenium",
    "html5", "css3", "sass", "tailwind css", "bootstrap",
]

EDUCATION_KEYWORDS = [
    "b.tech", "btech", "b.e", "bachelor of engineering", "bachelor of technology",
    "m.tech", "mtech", "master of technology", "mba", "mca", "bca",
    "b.sc", "m.sc", "bachelor of science", "master of science",
    "phd", "ph.d", "doctorate", "diploma", "12th", "high school",
]


def extract_text_from_file(filepath: str) -> str:
    """Extract raw text from a PDF or plain-text resume file."""
    if filepath.lower().endswith(".pdf"):
        text_parts = []
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                text_parts.append(page_text)
        return "\n".join(text_parts)
    else:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()


def extract_email(text: str) -> Optional[str]:
    match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else None


def extract_phone(text: str) -> Optional[str]:
    match = re.search(r"(\+?\d{1,3}[-.\s]?)?\d{10}", text)
    return match.group(0) if match else None


def extract_name(text: str) -> Optional[str]:
    """Naive heuristic: the first non-empty line that isn't an email/phone
    is usually the candidate's name at the top of a resume."""
    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if "@" in line or re.search(r"\d{5,}", line):
            continue
        if len(line.split()) <= 5:
            return line
        break
    return None


def extract_skills(text: str) -> list:
    text_lower = text.lower()
    found = []
    for skill in SKILL_DB:
        # word-boundary-ish match so "go" doesn't match inside "good"
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(skill) + r"(?![a-zA-Z0-9])"
        if re.search(pattern, text_lower):
            found.append(skill)
    return found


def extract_education(text: str) -> list:
    text_lower = text.lower()
    found = []
    for kw in EDUCATION_KEYWORDS:
        if kw in text_lower:
            found.append(kw)
    return found


def extract_experience_years(text: str) -> Optional[float]:
    """Look for patterns like '3 years', '3+ years', '2.5 years of experience'."""
    matches = re.findall(r"(\d+(?:\.\d+)?)\+?\s*years?", text.lower())
    if matches:
        return max(float(m) for m in matches)
    return None


def parse_resume(filepath: str, filename: str) -> dict:
    text = extract_text_from_file(filepath)
    skills = extract_skills(text)
    education = extract_education(text)
    return {
        "filename": filename,
        "raw_text": text,
        "candidate_name": extract_name(text),
        "email": extract_email(text),
        "phone": extract_phone(text),
        "skills": ", ".join(skills),
        "education": ", ".join(education),
        "experience_years": extract_experience_years(text),
    }
