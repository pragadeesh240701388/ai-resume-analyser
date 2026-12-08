"""
ai_analyzer.py
Sends the resume + job description to a local Ollama model and parses
back a structured analysis (ATS score, matching/missing skills,
suggestions, rewrite, interview readiness).
"""

import json
import re
import requests

OLLAMA_URL = "http://localhost:11434/api/generate"

SYSTEM_PROMPT = """You are an experienced technical recruiter and ATS (Applicant \
Tracking System) expert. You will be given a candidate's resume text and a job \
description. Analyze how well the resume matches the job.

Respond with ONLY a single valid JSON object, no markdown fences, no commentary, \
matching exactly this schema:

{
  "ats_score": <integer 0-100>,
  "matching_skills": [<strings>],
  "missing_skills": [<strings>],
  "strengths": [<strings>],
  "weaknesses": [<strings>],
  "suggestions": {
    "high": [<strings>],
    "medium": [<strings>],
    "low": [<strings>]
  },
  "interview_readiness": "<Good | Average | Needs Work>",
  "rewritten_summary": "<a 2-4 sentence improved professional summary tailored to the job>"
}

Rules:
- ats_score should reflect keyword coverage, relevant experience, and formatting cues you can infer from the text.
- Keep skill lists concise (max ~10 items each).
- Suggestions should be specific and actionable, not generic.
- Output nothing except the JSON object.
"""


def _build_prompt(resume_text: str, job_description: str) -> str:
    return (
        f"{SYSTEM_PROMPT}\n\n"
        f"Resume:\n{resume_text}\n\n"
        f"Job Description:\n{job_description}\n"
    )


def _extract_json(raw_text: str) -> dict:
    """Best-effort extraction of a JSON object from a model response,
    even if it wrapped it in markdown fences or added stray text."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(json)?", "", cleaned.strip(), flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"```$", "", cleaned.strip()).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Fall back to grabbing the first {...} block
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = cleaned[start:end + 1]
        return json.loads(candidate)

    raise ValueError("Could not parse a valid JSON analysis from the model's response.")


def get_available_models() -> list:
    """Query Ollama for locally installed models."""
    try:
        resp = requests.get("http://localhost:11434/api/tags", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        return [m["name"] for m in data.get("models", [])]
    except requests.exceptions.RequestException:
        return []


def analyze_resume(resume_text: str, job_description: str, model: str) -> dict:
    """
    Calls the local Ollama model and returns a parsed analysis dict.
    Raises RuntimeError / ValueError on failure with a readable message.
    """
    prompt = _build_prompt(resume_text, job_description)

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3},
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=180)
        response.raise_for_status()
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Could not connect to Ollama at localhost:11434. "
            "Make sure Ollama is running (`ollama serve`) and the model is pulled."
        )
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Ollama request failed: {e}")

    raw_output = response.json().get("response", "")
    return _extract_json(raw_output)
