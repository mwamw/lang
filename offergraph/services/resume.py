from __future__ import annotations

import json

from offergraph.agents.llm import HeuristicLLM, complete_json, get_llm_provider
from offergraph.schemas import CandidateProfile, EvidenceItem, NormalizedJob, ResumeBullet, ResumeVariant


def _evidence_by_skill(profile: CandidateProfile, skills: list[str]) -> dict[str, list[EvidenceItem]]:
    index: dict[str, list[EvidenceItem]] = {}
    wanted = {skill.lower() for skill in skills}
    for item in profile.evidence:
        for skill in item.skills:
            key = skill.lower()
            if key in wanted:
                index.setdefault(key, []).append(item)
    return index


def _build_resume_variant_rules(profile: CandidateProfile, normalized: NormalizedJob) -> ResumeVariant:
    target_skills = [*normalized.required_skills, *normalized.preferred_skills]
    evidence_index = _evidence_by_skill(profile, target_skills)
    bullets: list[ResumeBullet] = []
    warnings: list[str] = []

    for project in profile.projects:
        relevant_skills = sorted({skill for skill in project.skills if skill.lower() in {s.lower() for s in target_skills}})
        if not relevant_skills:
            continue

        evidence_ids = [evidence_id for evidence_id in project.evidence_ids if evidence_id in {e.id for e in profile.evidence}]
        for skill in relevant_skills[:3]:
            evidence_ids.extend(item.id for item in evidence_index.get(skill.lower(), [])[:2])
        evidence_ids = sorted(set(evidence_ids))

        if not evidence_ids:
            warnings.append(f"Project '{project.name}' has relevant skills but no verifiable evidence.")

        outcome = project.outcomes[0] if project.outcomes else project.summary
        bullet_text = (
            f"{project.role} on {project.name}: {outcome} "
            f"using {', '.join(relevant_skills[:4])}."
        )
        bullets.append(
            ResumeBullet(
                text=bullet_text,
                evidence_ids=evidence_ids,
                target_skills=relevant_skills,
                confidence=0.85 if evidence_ids else 0.45,
            )
        )

    missing_required = [
        skill
        for skill in normalized.required_skills
        if skill.lower() not in profile.skill_names()
    ]
    if missing_required:
        warnings.append(f"Missing required skills: {', '.join(missing_required[:6])}.")

    summary = (
        f"{profile.headline} targeting {normalized.job.title} at {normalized.job.company}. "
        f"Strongest overlap: {', '.join(target_skills[:6])}."
    )
    return ResumeVariant(
        job_id=normalized.job.id,
        summary=summary,
        bullets=bullets[:6],
        ats_keywords=target_skills[:18],
        warnings=warnings,
    )


def build_resume_variant(profile: CandidateProfile, normalized: NormalizedJob) -> ResumeVariant:
    base = _build_resume_variant_rules(profile, normalized)
    llm = get_llm_provider()
    if isinstance(llm, HeuristicLLM):
        return base

    allowed_evidence = {item.id for item in profile.evidence}
    prompt = {
        "task": "Rewrite this resume variant for the target job. Return JSON only.",
        "constraints": [
            "Do not invent employers, metrics, projects, skills, or evidence IDs.",
            "Each bullet must keep evidence_ids from the allowed list only.",
            "Prefer concise, high-signal English resume bullets.",
        ],
        "job": normalized.model_dump(mode="json"),
        "candidate": profile.model_dump(mode="json"),
        "base_resume": base.model_dump(mode="json"),
        "allowed_evidence_ids": sorted(allowed_evidence),
        "schema": {
            "summary": "string",
            "bullets": [
                {
                    "text": "string",
                    "evidence_ids": ["string"],
                    "target_skills": ["string"],
                    "confidence": 0.0,
                }
            ],
            "ats_keywords": ["string"],
            "warnings": ["string"],
        },
    }
    try:
        data = complete_json(
            llm,
            json.dumps(prompt, ensure_ascii=False),
            system="You are an evidence-first technical resume editor. Return valid JSON only.",
            json_model=ResumeVariant,
        )
    except ValueError:
        return base
    bullets = []
    for item in data.get("bullets", []):
        evidence_ids = [evidence_id for evidence_id in item.get("evidence_ids", []) if evidence_id in allowed_evidence]
        bullets.append(
            ResumeBullet(
                text=item.get("text", ""),
                evidence_ids=evidence_ids,
                target_skills=item.get("target_skills", []),
                confidence=item.get("confidence", 0.75 if evidence_ids else 0.45),
            )
        )
    if not bullets:
        bullets = base.bullets

    return ResumeVariant(
        job_id=normalized.job.id,
        summary=data.get("summary") or base.summary,
        bullets=bullets[:6],
        ats_keywords=data.get("ats_keywords") or base.ats_keywords,
        warnings=[*(base.warnings), *data.get("warnings", [])],
    )


def evidence_coverage(variant: ResumeVariant) -> float:
    if not variant.bullets:
        return 0
    covered = sum(1 for bullet in variant.bullets if bullet.evidence_ids)
    return round(covered / len(variant.bullets), 3)
