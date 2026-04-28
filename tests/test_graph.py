from pathlib import Path

from offergraph.runner import run_from_files


def test_graph_builds_application_packets():
    state = run_from_files(Path("samples/profile.json"), Path("samples/jobs.json"), approve_all=True)

    assert len(state["application_packets"]) == 2
    assert all(packet.status == "approved" for packet in state["application_packets"])
    assert state["recruiter_feedback"]
    assert state["interview_questions"]
    assert any("Built 2 application packets" in line for line in state["audit_log"])

