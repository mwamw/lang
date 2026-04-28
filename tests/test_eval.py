from pathlib import Path

from offergraph.evals.offline import run_offline_eval


def test_offline_eval_passes_sample_dataset():
    result = run_offline_eval(Path("samples/profile.json"), Path("samples/jobs.json"))

    assert result.passed
    assert result.evidence_coverage >= 0.7
    assert result.interview_question_count >= 6

