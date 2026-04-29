from __future__ import annotations

import hashlib
import re

import httpx

from offergraph.agents.llm import complete_json, get_llm_provider
from offergraph.schemas import JobPosting


def job_from_text(text: str, *, company: str = "Unknown", title: str = "Imported Role") -> JobPosting:
    llm = get_llm_provider()
    
    clean = re.sub(r"\s+", " ", text).strip()
    digest = hashlib.sha1(clean.encode("utf-8")).hexdigest()[:10]
    
    system_prompt = f"""You are an expert technical recruiter analyzing a job posting or JD.
You MUST return ONLY valid JSON matching this exact schema:
{{
  "id": "imported-{digest}",
  "company": "{company}",
  "title": "{title}",
  "location": "string (e.g. Remote, New York)",
  "description": "string (A detailed, well-written summary of the role, max 4000 chars)",
  "requirements": ["string (hard technical or process requirements)"],
  "nice_to_have": ["string (optional or preferred skills)"],
  "seniority": "intern|junior|mid|senior|staff"
}}

Rules:
1. Ensure `seniority` matches exactly one of the enum values: intern, junior, mid, senior, staff.
2. `requirements` and `nice_to_have` should be concise, professional bullet points.
3. If real company or title is found in the text, use those instead of the defaults.
"""

    prompt = f"Parse the following job posting text into JSON:\n\n{text[:6000]}"
    
    data = complete_json(llm, prompt, system=system_prompt, json_model=JobPosting)
    
    if "id" not in data or not data["id"]:
        data["id"] = f"imported-{digest}"
        
    return JobPosting(**data)


def job_from_url(url: str, *, company: str = "Unknown", title: str = "Imported Role") -> JobPosting:
    response = httpx.get(url, timeout=15, follow_redirects=True)
    response.raise_for_status()
    text = re.sub(r"<(script|style).*?</\\1>", " ", response.text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    job = job_from_text(text, company=company, title=title)
    return job.model_copy(update={"source_url": url})

