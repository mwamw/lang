from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from offergraph.schemas import OfferGraphState, RecruiterFeedback
from offergraph.services.recruiter_panel import run_recruiter_panel


def recruiter_panel_node(state: OfferGraphState) -> dict[str, Any]:
    scores = {item.job_id: item for item in state.get("match_scores", [])}
    feedback: list[RecruiterFeedback] = []
    for resume in state.get("resume_variants", []):
        match = scores.get(resume.job_id)
        if match:
            feedback.extend(run_recruiter_panel(match, resume))
    return {"recruiter_feedback": feedback, "audit_log": [f"Collected {len(feedback)} panel reviews."]}


def build_recruiter_panel_subgraph():
    graph = StateGraph(OfferGraphState)
    graph.add_node("run_panel", recruiter_panel_node)
    graph.add_edge(START, "run_panel")
    graph.add_edge("run_panel", END)
    return graph.compile()

