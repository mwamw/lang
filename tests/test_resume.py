from pathlib import Path

from offergraph.repositories.json_loader import load_jobs, load_profile
from offergraph.services.job_parser import normalize_job
from offergraph.services.resume import build_resume_variant, evidence_coverage


def test_resume_variant_keeps_claims_tied_to_evidence():
    profile = load_profile(Path("samples/profile.json"))
    job = load_jobs(Path("samples/jobs.json"))[0]
    resume = build_resume_variant(profile, normalize_job(job, profile.skill_names()))

    assert resume.bullets
    assert evidence_coverage(resume) >= 0.8
    assert "langgraph" in resume.summary.lower()
