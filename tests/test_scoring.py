from pathlib import Path

from offergraph.repositories.json_loader import load_jobs, load_profile
from offergraph.services.job_parser import normalize_job
from offergraph.services.scoring import score_job_match


def test_agent_platform_scores_higher_than_cloud_data():
    profile = load_profile(Path("samples/profile.json"))
    jobs = load_jobs(Path("samples/jobs.json"))
    scores = {
        job.id: score_job_match(profile, normalize_job(job, profile.skill_names())).score
        for job in jobs
    }

    assert scores["job-agent-platform"] > scores["job-cloud-data"]
