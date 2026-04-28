from apps.api.main import RunRequest, create_run, list_runs, samples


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
