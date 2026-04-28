from __future__ import annotations

from offergraph.schemas import CampaignPlan, MatchScore, NormalizedJob


def build_campaign_plan(normalized: NormalizedJob, match: MatchScore) -> CampaignPlan:
    if match.score >= 0.75:
        priority = "high"
        strategy = "Apply with tailored evidence-first resume and a direct hiring-manager note."
    elif match.score >= 0.55:
        priority = "medium"
        strategy = "Patch the top skill gaps, then apply with a focused project appendix."
    else:
        priority = "low"
        strategy = "Treat as a learning target; build missing evidence before applying."

    actions = [
        "Generate resume variant tied to verifiable artifacts.",
        "Run recruiter-panel critique and revise weak claims.",
    ]
    if match.missing_skills:
        actions.append(f"Prepare gap notes for: {', '.join(match.missing_skills[:4])}.")
    if normalized.risk_flags:
        actions.append(f"Clarify risks before applying: {'; '.join(normalized.risk_flags[:2])}.")

    return CampaignPlan(job_id=normalized.job.id, priority=priority, strategy=strategy, next_actions=actions)

