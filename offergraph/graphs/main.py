from __future__ import annotations

from collections import defaultdict
from typing import Any

from langgraph.graph import END, START, StateGraph

try:
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
except Exception:  # pragma: no cover - compatibility fallback for older releases.
    MemorySaver = None  # type: ignore[assignment]
    JsonPlusSerializer = None  # type: ignore[assignment]

from offergraph.schemas import (
    ApplicationPacket,
    MemoryRecord,
    OfferGraphState,
)
from offergraph.graphs.subgraphs.interview_drill import interview_drill_node
from offergraph.graphs.subgraphs.recruiter_panel import recruiter_panel_node
from offergraph.graphs.subgraphs.resume_evidence import build_resumes_node
from offergraph.services.job_parser import normalize_job
from offergraph.services.campaign import build_campaign_plan
from offergraph.services.scoring import score_job_match


def _audit(message: str) -> dict[str, list[str]]:
    return {"audit_log": [message]}


def load_career_memory(state: OfferGraphState) -> dict[str, Any]:
    profile = state.get("profile")
    records: list[MemoryRecord] = []
    if profile:
        for constraint in profile.constraints:
            records.append(MemoryRecord(kind="preference", key="constraint", value=constraint, weight=0.7))
    return {"memory_records": records, "audit_log": ["Loaded career memory from profile constraints."]}


def normalize_jobs_node(state: OfferGraphState) -> dict[str, Any]:
    profile = state.get("profile")
    known_skills = profile.skill_names() if profile else set()
    normalized = [normalize_job(job, known_skills) for job in state.get("raw_jobs", [])]
    return {"normalized_jobs": normalized, "audit_log": [f"Normalized {len(normalized)} job postings."]}


def score_jobs_node(state: OfferGraphState) -> dict[str, Any]:
    profile = state.get("profile")
    if not profile:
        return _audit("Skipped scoring because profile is missing.")
    scores = [score_job_match(profile, item) for item in state.get("normalized_jobs", [])]
    scores.sort(key=lambda item: item.score, reverse=True)
    return {"match_scores": scores, "audit_log": [f"Scored {len(scores)} opportunities."]}


def plan_campaigns_node(state: OfferGraphState) -> dict[str, Any]:
    normalized_by_id = {item.job.id: item for item in state.get("normalized_jobs", [])}
    plans = [
        build_campaign_plan(normalized_by_id[score.job_id], score)
        for score in state.get("match_scores", [])
        if score.job_id in normalized_by_id
    ]
    return {"campaign_plans": plans, "audit_log": [f"Built {len(plans)} campaign plans."]}


def approval_gate_node(state: OfferGraphState) -> dict[str, Any]:
    approvals = state.get("approvals", {})
    pending = [plan.job_id for plan in state.get("campaign_plans", []) if not approvals.get(plan.job_id)]
    if pending:
        return {"audit_log": [f"Approval required for application packets: {', '.join(pending)}."]}
    return {"audit_log": ["All application packets pre-approved."]}


def build_packets_node(state: OfferGraphState) -> dict[str, Any]:
    approvals = state.get("approvals", {})
    resumes = {item.job_id: item for item in state.get("resume_variants", [])}
    plans = {item.job_id: item for item in state.get("campaign_plans", [])}

    feedback_by_job: dict[str, list[RecruiterFeedback]] = defaultdict(list)
    for item in state.get("recruiter_feedback", []):
        feedback_by_job[item.job_id].append(item)

    questions_by_job = defaultdict(list)
    for item in state.get("interview_questions", []):
        questions_by_job[item.job_id].append(item)

    packets: list[ApplicationPacket] = []
    for job_id, resume in resumes.items():
        plan = plans.get(job_id)
        if not plan:
            continue
        packets.append(
            ApplicationPacket(
                job_id=job_id,
                status="approved" if approvals.get(job_id) else "needs_approval",
                resume=resume,
                plan=plan,
                feedback=feedback_by_job[job_id],
                interview_questions=questions_by_job[job_id],
            )
        )
    return {"application_packets": packets, "audit_log": [f"Built {len(packets)} application packets."]}


def update_memory_node(state: OfferGraphState) -> dict[str, Any]:
    records: list[MemoryRecord] = []
    for score in state.get("match_scores", []):
        for skill in score.missing_skills[:3]:
            records.append(MemoryRecord(kind="weakness", key=skill, value=f"Gap found for job {score.job_id}", weight=0.6))
    for packet in state.get("application_packets", []):
        records.append(MemoryRecord(kind="application", key=packet.job_id, value=packet.status, weight=0.8))
    return {"memory_records": records, "audit_log": [f"Updated memory with {len(records)} records."]}


def build_offer_graph():
    graph = StateGraph(OfferGraphState)
    graph.add_node("career_memory", load_career_memory)
    graph.add_node("normalize_jobs", normalize_jobs_node)
    graph.add_node("score_jobs", score_jobs_node)
    graph.add_node("plan_campaigns", plan_campaigns_node)
    graph.add_node("resume_evidence", build_resumes_node)
    graph.add_node("recruiter_panel", recruiter_panel_node)
    graph.add_node("interview_drill", interview_drill_node)
    graph.add_node("approval_gate", approval_gate_node)
    graph.add_node("build_packets", build_packets_node)
    graph.add_node("update_memory", update_memory_node)

    graph.add_edge(START, "career_memory")
    graph.add_edge("career_memory", "normalize_jobs")
    graph.add_edge("normalize_jobs", "score_jobs")
    graph.add_edge("score_jobs", "plan_campaigns")
    graph.add_edge("plan_campaigns", "resume_evidence")
    graph.add_edge("resume_evidence", "recruiter_panel")
    graph.add_edge("recruiter_panel", "interview_drill")
    graph.add_edge("interview_drill", "approval_gate")
    graph.add_edge("approval_gate", "build_packets")
    graph.add_edge("build_packets", "update_memory")
    graph.add_edge("update_memory", END)

    if MemorySaver and JsonPlusSerializer:
        serializer = JsonPlusSerializer(pickle_fallback=True)
        return graph.compile(checkpointer=MemorySaver(serde=serializer))
    return graph.compile()


offer_graph = build_offer_graph()
