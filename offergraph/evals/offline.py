from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from offergraph.repositories.json_loader import load_jobs, load_profile
from offergraph.runner import run_from_files
from offergraph.services.resume import evidence_coverage


@dataclass
class EvalResult:
    score: float
    evidence_coverage: float
    approval_ready_rate: float
    interview_question_count: int
    passed: bool

    def as_dict(self) -> dict[str, float | int | bool]:
        return {
            "score": self.score,
            "evidence_coverage": self.evidence_coverage,
            "approval_ready_rate": self.approval_ready_rate,
            "interview_question_count": self.interview_question_count,
            "passed": self.passed,
        }


def run_offline_eval(profile_path: Path, jobs_path: Path) -> EvalResult:
    profile = load_profile(profile_path)
    jobs = load_jobs(jobs_path)
    state = run_from_files(profile_path, jobs_path, approve_all=True)
    resumes = state.get("resume_variants", [])
    packets = state.get("application_packets", [])
    scores = state.get("match_scores", [])
    avg_score = sum(item.score for item in scores) / max(len(scores), 1)
    avg_coverage = sum(evidence_coverage(item) for item in resumes) / max(len(resumes), 1)
    approval_ready_rate = sum(1 for packet in packets if packet.status == "approved") / max(len(jobs), 1)
    question_count = len(state.get("interview_questions", []))
    passed = bool(profile.evidence) and avg_coverage >= 0.7 and approval_ready_rate >= 1 and question_count >= len(jobs) * 3
    return EvalResult(
        score=round(avg_score, 3),
        evidence_coverage=round(avg_coverage, 3),
        approval_ready_rate=round(approval_ready_rate, 3),
        interview_question_count=question_count,
        passed=passed,
    )

