from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from offergraph.graphs.main import offer_graph
from offergraph.repositories.json_loader import load_jobs, load_profile
from offergraph.schemas import OfferGraphState


def run_from_files(profile_path: Path, jobs_path: Path, approve_all: bool = False) -> OfferGraphState:
    profile = load_profile(profile_path)
    jobs = load_jobs(jobs_path)
    approvals = {job.id: True for job in jobs} if approve_all else {}
    state: OfferGraphState = {
        "profile": profile,
        "raw_jobs": jobs,
        "approvals": approvals,
    }
    config = {"configurable": {"thread_id": f"offergraph-{uuid4().hex}"}}
    return offer_graph.invoke(state, config=config)

