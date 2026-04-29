from __future__ import annotations

from offergraph.agents.llm import complete_json, get_llm_provider
from offergraph.schemas import CandidateProfile


def profile_from_text(text: str, *, name: str = "候选人", target_role: str = "AI Engineer") -> CandidateProfile:
    llm = get_llm_provider()
    
    system_prompt = f"""You are an expert HR agent parsing raw resume text into structured JSON.
You MUST return ONLY valid JSON matching this exact schema:
{{
  "name": "{name}",
  "target_roles": ["{target_role}"],
  "location": "string (e.g. Remote, city)",
  "years_experience": number (float, e.g. 5.5),
  "headline": "string (A short professional summary, max 240 chars)",
  "skills": [
    {{"name": "string", "category": "language|framework|data|cloud|ai|product|process", "years": number, "confidence": number (between 0.0 and 1.0)}}
  ],
  "projects": [
    {{"name": "string", "role": "string", "summary": "string", "outcomes": ["string"], "skills": ["string"], "evidence_ids": ["string (e.g. ev-1)"]}}
  ],
  "evidence": [
    {{"id": "string (matching evidence_ids)", "type": "repo|commit|pr|blog|demo|benchmark|doc|metric", "title": "string", "summary": "string", "skills": ["string"], "impact_score": number (between 0.0 and 1.0)}}
  ],
  "constraints": ["string (e.g. Cannot relocate, requires visa)"]
}}

Rules:
1. Ensure `evidence_ids` in `projects` refer to valid `id` fields in `evidence`.
2. Do not write markdown blocks around JSON.
"""

    prompt = f"Parse the following candidate profile text into JSON:\n\n{text[:6000]}"
    
    data = complete_json(llm, prompt, system=system_prompt, json_model=CandidateProfile)
    if "name" not in data or not data["name"]:
        data["name"] = name
    if "target_roles" not in data or not data["target_roles"]:
        data["target_roles"] = [target_role]
        
    return CandidateProfile(**data)

