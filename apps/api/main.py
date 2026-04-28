from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from offergraph.config import get_settings
from offergraph.graphs.main import offer_graph
from offergraph.repositories.json_loader import load_jobs, load_profile
from offergraph.repositories.run_store import SqliteRunStore, record_summary
from offergraph.schemas import CandidateProfile, JobPosting, OfferGraphState

app = FastAPI(title="OfferGraph API", version="0.1.0")
settings = get_settings()
store = SqliteRunStore(settings.database_url)
web_root = Path(__file__).resolve().parents[1] / "web"
if web_root.exists():
    app.mount("/static", StaticFiles(directory=web_root), name="static")


class RunRequest(BaseModel):
    profile: CandidateProfile
    jobs: list[JobPosting] = Field(default_factory=list)
    approve_all: bool = False


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def dashboard():
    index = web_root / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"name": "OfferGraph API", "docs": "/docs"}


@app.get("/samples")
def samples():
    return {
        "profile": jsonable_encoder(load_profile(settings.sample_profile_path)),
        "jobs": jsonable_encoder(load_jobs(settings.sample_jobs_path)),
    }


@app.post("/runs")
def create_run(payload: RunRequest):
    approvals = {job.id: True for job in payload.jobs} if payload.approve_all else {}
    state: OfferGraphState = {
        "profile": payload.profile,
        "raw_jobs": payload.jobs,
        "approvals": approvals,
    }
    config = {"configurable": {"thread_id": f"api-{uuid4().hex}"}}
    result = offer_graph.invoke(state, config=config)
    record = store.save(dict(result))
    encoded = jsonable_encoder(result)
    encoded["run_id"] = record.id
    return encoded


@app.get("/runs")
def list_runs(limit: int = 20):
    return [record_summary(record) for record in store.list(limit=limit)]


@app.get("/runs/{run_id}")
def get_run(run_id: str):
    record = store.get(run_id)
    if not record:
        return {"error": "run not found"}
    payload = json.loads(record.payload)
    payload["run_id"] = record.id
    return payload
