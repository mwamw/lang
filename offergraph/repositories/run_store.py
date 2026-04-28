from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import DateTime, Float, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class RunRecord(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    candidate_name: Mapped[str] = mapped_column(String(160), default="")
    job_count: Mapped[int] = mapped_column(Integer, default=0)
    packet_count: Mapped[int] = mapped_column(Integer, default=0)
    top_score: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(32), default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    payload: Mapped[str] = mapped_column(Text)


class SqliteRunStore:
    def __init__(self, database_url: str = "sqlite:///data/offergraph.sqlite3") -> None:
        if database_url.startswith("sqlite:///"):
            db_path = Path(database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(database_url, future=True)
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(self.engine, expire_on_commit=False, class_=Session)

    def save(self, state: dict[str, Any]) -> RunRecord:
        run_id = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8]}"
        profile = state.get("profile")
        scores = state.get("match_scores", [])
        packets = state.get("application_packets", [])
        record = RunRecord(
            id=run_id,
            candidate_name=getattr(profile, "name", "") if profile else "",
            job_count=len(state.get("raw_jobs", [])),
            packet_count=len(packets),
            top_score=max((score.score for score in scores), default=0),
            payload=json.dumps(state, default=_json_default, indent=2),
        )
        with self.session_factory() as session:
            session.add(record)
            session.commit()
            session.refresh(record)
        return record

    def list(self, limit: int = 20) -> list[RunRecord]:
        with self.session_factory() as session:
            stmt = select(RunRecord).order_by(RunRecord.created_at.desc()).limit(limit)
            return list(session.scalars(stmt))

    def get(self, run_id: str) -> RunRecord | None:
        with self.session_factory() as session:
            return session.get(RunRecord, run_id)


class JsonRunStore:
    def __init__(self, root: Path = Path("data/runs")) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, state: dict[str, Any]) -> Path:
        run_id = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8]}"
        path = self.root / f"{run_id}.json"
        path.write_text(json.dumps(state, default=_json_default, indent=2), encoding="utf-8")
        return path


def record_summary(record: RunRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "candidate_name": record.candidate_name,
        "job_count": record.job_count,
        "packet_count": record.packet_count,
        "top_score": record.top_score,
        "status": record.status,
        "created_at": record.created_at.isoformat(),
    }


def _json_default(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)
