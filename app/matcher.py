"""
Matching / scoring engine.

Per the assignment brief, matching should be done with an LLM
("Compare the following resume with this job description and rate fit
on 1-10 with justification"). This module implements that exact prompt
against a real LLM API (Anthropic or OpenAI - whichever key is present
in the environment).

If no API key is configured, it automatically falls back to a local,
offline scorer (TF-IDF cosine similarity + skill-overlap) so the app
is fully runnable and demoable without any paid API access. The method
actually used for a given match is recorded on the Match record
(`method_used`) for transparency.
"""
import os
import re
import json
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.extractor import extract_skills

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# --------------------------------------------------------------------------
# The exact LLM prompt used for semantic matching (also documented in README)
# --------------------------------------------------------------------------
LLM_PROMPT_TEMPLATE = """You are an expert technical recruiter.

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
{{"score": <integer 1-10>, "justification": "<2-3 sentence explanation citing specific matching or missing skills>"}}
"""


def _call_anthropic(prompt: str) -> dict:
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": "claude-sonnet-4-6",
            "max_tokens": 300,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    text = "".join(
        block.get("text", "") for block in data.get("content", [])
        if block.get("type") == "text"
    )
    return _parse_llm_json(text)


def _call_openai(prompt: str) -> dict:
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    text = data["choices"][0]["message"]["content"]
    return _parse_llm_json(text)


def _parse_llm_json(text: str) -> dict:
    cleaned = text.strip().strip("```json").strip("```").strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(0)
    parsed = json.loads(cleaned)
    return {
        "score": float(parsed["score"]),
        "justification": parsed["justification"],
    }


def score_with_llm(resume_text: str, jd_text: str) -> dict:
    prompt = LLM_PROMPT_TEMPLATE.format(resume_text=resume_text[:6000], jd_text=jd_text[:3000])
    if ANTHROPIC_API_KEY:
        return _call_anthropic(prompt)
    if OPENAI_API_KEY:
        return _call_openai(prompt)
    raise RuntimeError("No LLM API key configured")


def score_with_tfidf(resume_text: str, jd_text: str) -> dict:
    """Offline fallback: TF-IDF cosine similarity + skill overlap.
    Produces a 1-10 score and a human-readable justification, mirroring
    what the LLM prompt above would return, without needing API access."""
    resume_skills = set(extract_skills(resume_text))
    jd_skills = set(extract_skills(jd_text))

    matched = sorted(resume_skills & jd_skills)
    missing = sorted(jd_skills - resume_skills)

    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        tfidf = vectorizer.fit_transform([resume_text, jd_text])
        similarity = cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0]
    except ValueError:
        similarity = 0.0

    skill_overlap_ratio = (len(matched) / len(jd_skills)) if jd_skills else similarity
    combined = (0.6 * skill_overlap_ratio) + (0.4 * similarity)
    score = round(1 + combined * 9, 1)
    score = max(1.0, min(10.0, score))

    if matched:
        justification = (
            f"Candidate matches {len(matched)}/{len(jd_skills) or len(matched)} required skills "
            f"({', '.join(matched[:6])}{'...' if len(matched) > 6 else ''}). "
        )
    else:
        justification = "Candidate shows little direct skill overlap with the job description. "
    if missing:
        justification += f"Missing: {', '.join(missing[:6])}{'...' if len(missing) > 6 else ''}. "
    justification += f"Overall text similarity score: {round(similarity, 2)}."

    return {
        "score": score,
        "justification": justification,
        "matched_skills": ", ".join(matched),
        "missing_skills": ", ".join(missing),
    }


def compute_match(resume_text: str, jd_text: str) -> dict:
    """Try the LLM first (if a key is configured); fall back to the local
    TF-IDF + skill-overlap scorer otherwise. Always returns:
    {score, justification, matched_skills, missing_skills, method_used}
    """
    if ANTHROPIC_API_KEY or OPENAI_API_KEY:
        try:
            result = score_with_llm(resume_text, jd_text)
            resume_skills = set(extract_skills(resume_text))
            jd_skills = set(extract_skills(jd_text))
            result["matched_skills"] = ", ".join(sorted(resume_skills & jd_skills))
            result["missing_skills"] = ", ".join(sorted(jd_skills - resume_skills))
            result["method_used"] = "llm"
            return result
        except Exception:
            pass  # fall through to local scorer

    result = score_with_tfidf(resume_text, jd_text)
    result["method_used"] = "local-tfidf"
    return result
