from __future__ import annotations

import hashlib
import re

from offergraph.schemas import CandidateProfile, CandidateSkill, EvidenceItem, EvidenceType, ProjectArtifact, SkillCategory
from offergraph.services.text import extract_skill_mentions, sentence_chunks


def profile_from_text(text: str, *, name: str = "候选人", target_role: str = "AI Engineer") -> CandidateProfile:
    clean = re.sub(r"\s+", " ", text).strip()
    skills = extract_skill_mentions(clean)
    if not skills:
        skills = _fallback_skills(clean)

    evidence_id = f"resume-{hashlib.sha1(clean.encode('utf-8')).hexdigest()[:10]}"
    chunks = sentence_chunks(text, limit=8)
    headline = chunks[0] if chunks else f"{target_role} candidate"
    project_summary = " ".join(chunks[1:4]) or headline

    return CandidateProfile(
        name=name,
        target_roles=[target_role],
        headline=headline[:240],
        skills=[
            CandidateSkill(name=skill, category=_skill_category(skill), years=0, confidence=0.65)
            for skill in skills[:18]
        ],
        projects=[
            ProjectArtifact(
                name="Resume Evidence",
                role=target_role,
                summary=project_summary[:600],
                outcomes=chunks[1:4],
                skills=skills[:12],
                evidence_ids=[evidence_id],
            )
        ],
        evidence=[
            EvidenceItem(
                id=evidence_id,
                type=EvidenceType.doc,
                title="Uploaded resume text",
                summary=clean[:900],
                skills=skills[:12],
                impact_score=0.65,
            )
        ],
    )


def _fallback_skills(text: str) -> list[str]:
    candidates = re.findall(r"[A-Za-z][A-Za-z0-9+#.]{2,}", text)
    seen: list[str] = []
    for item in candidates:
        if item.lower() not in {skill.lower() for skill in seen}:
            seen.append(item)
    return seen[:12]


def _skill_category(skill: str) -> SkillCategory:
    lower = skill.lower()
    if lower in {"python", "typescript", "javascript", "java", "go", "rust", "sql"}:
        return SkillCategory.language
    if lower in {"rag", "llm", "langgraph", "langchain", "evaluation"}:
        return SkillCategory.ai
    if lower in {"postgres", "vector"}:
        return SkillCategory.data
    if lower in {"aws", "docker", "kubernetes"}:
        return SkillCategory.cloud
    return SkillCategory.framework
