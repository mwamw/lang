from apps.api.main import (
    JobTextRequest,
    ResumeTextRequest,
    RunRequest,
    _stream_run_events,
    create_run,
    list_runs,
    parse_job,
    parse_resume,
    samples,
)


def test_api_sample_run_persists_result():
    sample_payload = samples()
    request = RunRequest.model_validate(
        {"profile": sample_payload["profile"], "jobs": sample_payload["jobs"], "approve_all": True}
    )
    payload = create_run(request)

    assert payload["run_id"]
    assert len(payload["application_packets"]) == 2

    listed = list_runs()
    assert any(item["id"] == payload["run_id"] for item in listed)


def test_stream_run_events_include_progress_and_final():
    sample_payload = samples()
    request = RunRequest.model_validate(
        {"profile": sample_payload["profile"], "jobs": sample_payload["jobs"], "approve_all": True}
    )

    events = list(_stream_run_events(request))

    assert any("event: progress" in event for event in events)
    assert any("event: final" in event for event in events)
    assert any("工作流已完成" in event for event in events)


def test_parse_resume_and_job_text_for_custom_inputs():
    profile = parse_resume(
        ResumeTextRequest(
            text="张三，Python 后端工程师，做过 RAG、FastAPI、Postgres 和 LangGraph 项目。",
            name="张三",
            target_role="AI 工程师",
        )
    )
    job = parse_job(
        JobTextRequest(
            text="招聘 AI 工程师，要求 Python、LangGraph、RAG、评测和 FastAPI 经验。",
            company="测试公司",
            title="AI 工程师",
        )
    )

    assert profile["name"] == "张三"
    assert profile["skills"]
    assert job["company"] == "测试公司"
    assert job["requirements"]
