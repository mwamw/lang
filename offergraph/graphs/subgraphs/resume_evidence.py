from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from offergraph.schemas import OfferGraphState
from offergraph.services.resume import build_resume_variant


def build_resumes_node(state: OfferGraphState) -> dict[str, Any]:
    profile = state.get("profile")
    if not profile:
        return {"audit_log": ["Skipped resume generation because profile is missing."]}
    variants = [build_resume_variant(profile, item) for item in state.get("normalized_jobs", [])]
    return {"resume_variants": variants, "audit_log": [f"Built {len(variants)} evidence-first resumes."]}


def build_resume_evidence_subgraph():
    graph = StateGraph(OfferGraphState)
    graph.add_node("build_resumes", build_resumes_node)
    graph.add_edge(START, "build_resumes")
    graph.add_edge("build_resumes", END)
    return graph.compile()

