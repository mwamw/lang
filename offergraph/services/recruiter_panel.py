from __future__ import annotations

import json
from statistics import mean

from offergraph.agents.llm import HeuristicLLM, complete_json, get_llm_provider
from offergraph.schemas import (
    MatchScore,
    RecruiterFeedback,
    RecruiterPersona,
    ResumeVariant,
)
from offergraph.services.resume import evidence_coverage


def _run_recruiter_panel_rules(match: MatchScore, resume: ResumeVariant) -> list[RecruiterFeedback]:
    coverage = evidence_coverage(resume)
    warning_penalty = min(len(resume.warnings) * 0.08, 0.25)
    base = max(min(match.score * 0.72 + coverage * 0.28 - warning_penalty, 1), 0)

    personas = [
        RecruiterPersona.ats,
        RecruiterPersona.recruiter,
        RecruiterPersona.hiring_manager,
        RecruiterPersona.skeptical_engineer,
    ]
    feedback: list[RecruiterFeedback] = []

    for persona in personas:
        persona_score = base
        concerns: list[str] = []
        strengths = [f"Direct skill overlap: {', '.join(match.matched_skills[:5]) or 'limited'}."]

        if persona == RecruiterPersona.ats:
            persona_score += 0.05 if len(resume.ats_keywords) >= 6 else -0.08
            if match.missing_skills:
                concerns.append(f"Keyword gaps: {', '.join(match.missing_skills[:5])}.")
        elif persona == RecruiterPersona.recruiter:
            if resume.warnings:
                concerns.extend(resume.warnings[:2])
            strengths.append("Resume summary is tailored to the target role.")
        elif persona == RecruiterPersona.hiring_manager:
            persona_score += 0.05 if len(resume.bullets) >= 3 else -0.1
            concerns.append("Needs clearer ownership and production impact." if coverage < 0.8 else "Impact is supported by evidence.")
        else:
            persona_score -= 0.08 if coverage < 1 else 0
            if coverage < 1:
                concerns.append("Some claims lack external proof.")

        persona_score = round(max(min(persona_score, 1), 0), 3)
        decision = "advance" if persona_score >= 0.72 else "maybe" if persona_score >= 0.5 else "reject"
        feedback.append(
            RecruiterFeedback(
                persona=persona,
                job_id=match.job_id,
                score=persona_score,
                strengths=strengths,
                concerns=concerns,
                decision=decision,
            )
        )

    panel_mean = mean(item.score for item in feedback)
    if panel_mean < 0.55:
        feedback.append(
            RecruiterFeedback(
                persona=RecruiterPersona.hiring_manager,
                job_id=match.job_id,
                score=round(panel_mean, 3),
                strengths=[],
                concerns=["Panel consensus is weak; improve project evidence before applying."],
                decision="reject",
            )
        )
    return feedback


def run_recruiter_panel(match: MatchScore, resume: ResumeVariant) -> list[RecruiterFeedback]:
    base = _run_recruiter_panel_rules(match, resume)
    llm = get_llm_provider()
    if isinstance(llm, HeuristicLLM):
        return base

    prompt = {
        "task": "Act as a hiring review panel and critique the resume for this job. Return JSON only.",
        "constraints": [
            "Use exactly these personas: ats, recruiter, hiring_manager, skeptical_engineer.",
            "Scores must be numbers between 0 and 1.",
            "Decisions must be one of: advance, maybe, reject.",
            "Be specific about missing evidence, weak ownership, and role fit.",
        ],
        "match_score": match.model_dump(mode="json"),
        "resume": resume.model_dump(mode="json"),
        "base_feedback": [item.model_dump(mode="json") for item in base],
        "schema": {
            "feedback": [
                {
                    "persona": "ats",
                    "score": 0.0,
                    "strengths": ["string"],
                    "concerns": ["string"],
                    "decision": "maybe",
                }
            ]
        },
    }
    from pydantic import BaseModel
    class FeedbackResponse(BaseModel):
        feedback: list[RecruiterFeedback]

    try:
        data = complete_json(
            llm,
            json.dumps(prompt, ensure_ascii=False),
            system="You are a strict technical hiring panel. Return valid JSON only.",
            expected_key="feedback",
            json_model=FeedbackResponse,
        )
    except ValueError:
        return base
    feedback: list[RecruiterFeedback] = []
    for item in data.get("feedback", []):
        feedback.append(
            RecruiterFeedback(
                persona=item.get("persona"),
                job_id=match.job_id,
                score=item.get("score", 0.5),
                strengths=item.get("strengths", []),
                concerns=item.get("concerns", []),
                decision=item.get("decision", "maybe"),
            )
        )
    return feedback or base
