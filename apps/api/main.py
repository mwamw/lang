from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from offergraph.config import get_settings
from offergraph.graphs.main import offer_graph
from offergraph.repositories.json_loader import load_jobs, load_profile
from offergraph.repositories.run_store import SqliteRunStore, record_summary
from offergraph.schemas import CandidateProfile, JobPosting, OfferGraphState
from offergraph.tools.job_importer import job_from_text
from offergraph.tools.profile_importer import profile_from_text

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


class ResumeTextRequest(BaseModel):
    text: str
    name: str = "候选人"
    target_role: str = "AI Engineer"


class JobTextRequest(BaseModel):
    text: str
    company: str = "Unknown"
    title: str = "Imported Role"


STEP_LABELS = {
    "Loaded career memory": "读取候选人记忆",
    "Normalized": "解析岗位描述",
    "Scored": "计算匹配分",
    "Built 2 campaign": "规划投递策略",
    "Built 1 campaign": "规划投递策略",
    "Built 0 campaign": "规划投递策略",
    "Built": "生成申请材料",
    "Collected": "招聘评审团打分",
    "Generated": "生成面试训练题",
    "Approval": "审批申请包",
    "All application": "审批申请包",
    "Updated memory": "写入长期记忆",
}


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


@app.post("/parse/resume")
def parse_resume(payload: ResumeTextRequest):
    try:
        return jsonable_encoder(profile_from_text(payload.text, name=payload.name, target_role=payload.target_role))
    except RuntimeError as e:
        if "OPENAI_API_KEY is required" in str(e):
            raise HTTPException(status_code=400, detail="未配置大模型 (OPENAI_API_KEY)。请在 .env 中配置后再使用此功能。")
        raise HTTPException(status_code=500, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail="大模型未能返回有效的 JSON 结构，提取失败，请重试或精简输入的文本。")


@app.post("/parse/job")
def parse_job(payload: JobTextRequest):
    try:
        return jsonable_encoder(job_from_text(payload.text, company=payload.company, title=payload.title))
    except RuntimeError as e:
        if "OPENAI_API_KEY is required" in str(e):
            raise HTTPException(status_code=400, detail="未配置大模型 (OPENAI_API_KEY)。请在 .env 中配置后再使用此功能。")
        raise HTTPException(status_code=500, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail="大模型未能返回有效的 JSON 结构，提取失败，请重试或精简输入的文本。")


def _run_state(payload: RunRequest) -> OfferGraphState:
    approvals = {job.id: True for job in payload.jobs} if payload.approve_all else {}
    return {
        "profile": payload.profile,
        "raw_jobs": payload.jobs,
        "approvals": approvals,
    }


def _step_label(message: str) -> str:
    for prefix, label in STEP_LABELS.items():
        if message.startswith(prefix):
            return label
    return "执行 Agent 节点"


def _progress_payload(state: dict[str, Any], event_index: int) -> dict[str, Any]:
    audit = state.get("audit_log") or []
    latest = audit[-1] if audit else "工作流已启动。"
    scores = state.get("match_scores") or []
    return {
        "event_index": event_index,
        "step": _step_label(latest),
        "message": latest,
        "metrics": {
            "jobs": len(state.get("raw_jobs") or []),
            "normalized_jobs": len(state.get("normalized_jobs") or []),
            "scores": len(scores),
            "plans": len(state.get("campaign_plans") or []),
            "resumes": len(state.get("resume_variants") or []),
            "feedback": len(state.get("recruiter_feedback") or []),
            "questions": len(state.get("interview_questions") or []),
            "packets": len(state.get("application_packets") or []),
            "memory": len(state.get("memory_records") or []),
            "top_score": max((score.score for score in scores), default=0),
        },
    }


def _sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(jsonable_encoder(data), ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


def _stream_run_events(payload: RunRequest) -> Iterable[str]:
    state = _run_state(payload)
    config = {"configurable": {"thread_id": f"api-stream-{uuid4().hex}"}}
    final_state: dict[str, Any] | None = None

    yield _sse(
        "start",
        {
            "step": "启动工作流",
            "message": "OfferGraph 正在初始化候选人资料、岗位列表和审批状态。",
            "metrics": {"jobs": len(payload.jobs), "packets": 0, "top_score": 0},
        },
    )

    try:
        for index, chunk in enumerate(offer_graph.stream(state, config=config, stream_mode="values")):
            final_state = dict(chunk)
            if index == 0:
                continue
            yield _sse("progress", _progress_payload(final_state, index))

        if final_state is None:
            final_state = dict(offer_graph.invoke(state, config=config))

        record = store.save(final_state)
        encoded = jsonable_encoder(final_state)
        encoded["run_id"] = record.id
        yield _sse(
            "final",
            {
                "run_id": record.id,
                "step": "完成",
                "message": "工作流已完成，申请包已写入历史记录。",
                "result": encoded,
                "metrics": _progress_payload(final_state, 0)["metrics"],
            },
        )
    except Exception as exc:
        yield _sse(
            "error",
            {
                "step": "执行失败",
                "message": str(exc),
                "error_type": type(exc).__name__,
            },
        )


@app.post("/runs")
def create_run(payload: RunRequest):
    state = _run_state(payload)
    config = {"configurable": {"thread_id": f"api-{uuid4().hex}"}}
    result = offer_graph.invoke(state, config=config)
    record = store.save(dict(result))
    encoded = jsonable_encoder(result)
    encoded["run_id"] = record.id
    return encoded


@app.post("/runs/stream")
def stream_run(payload: RunRequest):
    return StreamingResponse(_stream_run_events(payload), media_type="text/event-stream")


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
