from __future__ import annotations

import json
from pathlib import Path

from offergraph.schemas import CandidateProfile, JobPosting


def load_profile(path: Path) -> CandidateProfile:
    return CandidateProfile.model_validate_json(path.read_text(encoding="utf-8"))


def load_jobs(path: Path) -> list[JobPosting]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("jobs", [])
    return [JobPosting.model_validate(item) for item in payload]

