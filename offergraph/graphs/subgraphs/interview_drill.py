from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from offergraph.schemas import OfferGraphState
from offergraph.services.interview import generate_interview_questions


def interview_drill_node(state: OfferGraphState) -> dict[str, Any]:
    normalized = {item.job.id: item for item in state.get("normalized_jobs", [])}
    questions = []
    for score in state.get("match_scores", []):
        item = normalized.get(score.job_id)
        if item:
            questions.extend(generate_interview_questions(item, score))
    return {"interview_questions": questions, "audit_log": [f"Generated {len(questions)} interview questions."]}


def build_interview_drill_subgraph():
    graph = StateGraph(OfferGraphState)
    graph.add_node("generate_questions", interview_drill_node)
    graph.add_edge(START, "generate_questions")
    graph.add_edge("generate_questions", END)
    return graph.compile()

