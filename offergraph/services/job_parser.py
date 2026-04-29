from __future__ import annotations

import json

from offergraph.agents.llm import HeuristicLLM, complete_json, get_llm_provider
from offergraph.schemas import JobPosting, NormalizedJob
from offergraph.services.text import extract_skill_mentions, sentence_chunks, top_keywords


def _normalize_job_rules(job: JobPosting, known_skills: set[str] | None = None) -> NormalizedJob:
    requirement_text = "\n".join([job.description, *job.requirements])
    preferred_text = "\n".join(job.nice_to_have)
    required_skills = extract_skill_mentions(requirement_text, known_skills)
    preferred_skills = extract_skill_mentions(preferred_text, known_skills)

    if not required_skills:
        required_skills = top_keywords(requirement_text, limit=8)

    risk_flags: list[str] = []
    if "fast-paced" in job.description.lower() or "wear many hats" in job.description.lower():
        risk_flags.append("Ambiguous scope and high context switching.")
    if job.seniority in {"senior", "staff"} and "mentor" not in job.description.lower():
        risk_flags.append("Senior role does not describe mentorship expectations clearly.")

    return NormalizedJob(
        job=job,
        required_skills=required_skills,
        preferred_skills=[skill for skill in preferred_skills if skill not in required_skills],
        responsibilities=sentence_chunks(job.description, limit=6),
        risk_flags=risk_flags,
    )


def normalize_job(job: JobPosting, known_skills: set[str] | None = None) -> NormalizedJob:
    base = _normalize_job_rules(job, known_skills)
    llm = get_llm_provider()
    if isinstance(llm, HeuristicLLM):
        return base

    prompt = {
        "task": "Normalize this job posting for a job-search agent. Return JSON only.",
        "constraints": [
            "Extract concrete technical skills, responsibilities, and risk flags.",
            "Do not include generic words like team, build, product, experience as skills.",
            "Keep skill names short and canonical.",
        ],
        "job": job.model_dump(mode="json"),
        "known_candidate_skills": sorted(known_skills or []),
        "base_normalized": base.model_dump(mode="json"),
        "schema": {
            "required_skills": ["string"],
            "preferred_skills": ["string"],
            "responsibilities": ["string"],
            "risk_flags": ["string"],
        },
    }
    try:
        data = complete_json(
            llm,
            json.dumps(prompt, ensure_ascii=False),
            system="You are a precise technical recruiter parsing job descriptions. Return valid JSON only.",
            json_model=NormalizedJob,
        )
    except ValueError:
        return base
    return NormalizedJob(
        job=job,
        required_skills=data.get("required_skills") or base.required_skills,
        preferred_skills=data.get("preferred_skills") or base.preferred_skills,
        responsibilities=data.get("responsibilities") or base.responsibilities,
        risk_flags=data.get("risk_flags") or base.risk_flags,
    )
