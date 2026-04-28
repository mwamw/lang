from __future__ import annotations

from offergraph.schemas import CandidateProfile, MatchScore, NormalizedJob


SENIORITY_YEARS = {
    "intern": 0,
    "junior": 1,
    "mid": 3,
    "senior": 5,
    "staff": 8,
}


def score_job_match(profile: CandidateProfile, normalized: NormalizedJob) -> MatchScore:
    profile_skills = profile.skill_names()
    required = {skill.lower() for skill in normalized.required_skills}
    preferred = {skill.lower() for skill in normalized.preferred_skills}

    matched_required = sorted(required & profile_skills)
    matched_preferred = sorted(preferred & profile_skills)
    missing = sorted(required - profile_skills)

    required_score = len(matched_required) / max(len(required), 1)
    preferred_score = len(matched_preferred) / max(len(preferred), 1) if preferred else 0.5
    seniority_score = min(profile.years_experience / max(SENIORITY_YEARS[normalized.job.seniority], 1), 1)
    target_text = " ".join(profile.target_roles + [normalized.job.title]).lower()
    title_alignment = 0.08 if any(term in target_text for term in ["agent", "ai", "backend"]) else 0
    score = round(min((required_score * 0.62) + (preferred_score * 0.18) + (seniority_score * 0.12) + title_alignment, 1), 3)

    rationale = (
        f"Matched {len(matched_required)}/{len(required)} required skills and "
        f"{len(matched_preferred)}/{len(preferred)} preferred skills."
    )
    if missing:
        rationale += f" Primary gaps: {', '.join(missing[:4])}."

    return MatchScore(
        job_id=normalized.job.id,
        score=score,
        matched_skills=matched_required + matched_preferred,
        missing_skills=missing,
        rationale=rationale,
    )
