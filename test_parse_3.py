import os
from offergraph.env import load_project_env
from offergraph.agents.llm import get_llm_provider
from offergraph.tools.profile_importer import profile_from_text

load_project_env()

llm = get_llm_provider()
raw = llm.complete(
    "Parse the following candidate profile text into JSON:\n\n我叫李雷，有3年Python经验，做过AI推荐系统。", 
    system="""You are an expert HR agent parsing raw resume text into structured JSON.
You MUST return ONLY valid JSON matching this exact schema:
{
  "name": "候选人",
  "target_roles": ["AI Engineer"],
  "location": "string (e.g. Remote, city)",
  "years_experience": number (float, e.g. 5.5),
  "headline": "string (A short professional summary, max 240 chars)",
  "skills": [
    {"name": "string", "category": "language|framework|data|cloud|ai|product|process", "years": number, "confidence": number (between 0.0 and 1.0)}
  ],
  "projects": [
    {"name": "string", "role": "string", "summary": "string", "outcomes": ["string"], "skills": ["string"], "evidence_ids": ["string (e.g. ev-1)"]}
  ],
  "evidence": [
    {"id": "string (matching evidence_ids)", "type": "repo|commit|pr|blog|demo|benchmark|doc|metric", "title": "string", "summary": "string", "skills": ["string"], "impact_score": number (between 0.0 and 1.0)}
  ],
  "constraints": ["string (e.g. Cannot relocate, requires visa)"]
}

Rules:
1. Ensure `evidence_ids` in `projects` refer to valid `id` fields in `evidence`.
2. Do not write markdown blocks around JSON.
3. Return the result with content not only in your thinking process but also in the final output, without any markdown formatting.
"""
)
print("RAW OUTPUT LENGTH:", len(raw))
print("RAW OUTPUT:", repr(raw))
